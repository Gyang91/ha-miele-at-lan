"""Find out, on your own machine, how your appliances sign their answers.

Miele@LAN checks the signature of an appliance's answer to a status request
(custom_components/miele_lan/answer_check.py), but the form it checks is a
guess that no capture has confirmed yet. If Download diagnostics shows only
"mismatched" under answer_signature_checks, this script finds the real form
from a packet capture, without the household key ever leaving your network.

1. Capture the traffic between Home Assistant and one appliance for a minute
   or two (on the Home Assistant host, e.g. from the Advanced SSH & Web
   Terminal add-on with protection mode off):

       tcpdump -i any -s 0 -w /share/miele.pcap host <appliance-ip> and port 80

2. Run this script on the capture with your household key, from a copy of
   this repository (needs Python 3.11+ and the `cryptography` package):

       python3 tools/check_answer_signature.py miele.pcap \\
           --config-entries /config/.storage/core.config_entries

   The key can instead come from --keys keys.yaml (written by
   miele_lan_provision.py) or the MIELE_GROUP_KEY environment variable.
   Never pass it on the command line of a shared machine.

3. Share only what it prints. It holds no key, no signature and no
   appliance data: serial numbers are shortened to their last 4 digits.

What it does: it reassembles the HTTP exchanges from the capture (classic
pcap or pcapng; Ethernet, Linux "any" or raw IP), first checks the key on
Home Assistant's own signed requests, so a wrong key is not mistaken for an
unknown form, and then tries a wide set of canonical forms on every signed
answer: answer-style ("STATUS\\nContent-Type\\nDate\\n" + body) and request-
style ("METHOD\\nhost/resource\\nContent-Type\\nAccept\\nDate\\n" + body),
each with and without its headers, with either side's Date, and with the
body padded, unpadded, encrypted or empty.
"""

from __future__ import annotations

import argparse
import binascii
import hashlib
import hmac
import itertools
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

ACCEPT = "application/vnd.miele.v1+json"
DOMAIN = "miele_lan"
_FAB = re.compile(r"/Devices/(\d{12})(?=/|$)")


# --- Reading a capture -------------------------------------------------------


@dataclass
class Segment:
    src: tuple[str, int]
    dst: tuple[str, int]
    seq: int
    payload: bytes


def _packets(data: bytes) -> Iterator[tuple[int, bytes]]:
    """(link type, frame) of every packet in a pcap or pcapng file."""
    magic = data[:4]
    if magic == b"\x0a\x0d\x0d\x0a":
        yield from _pcapng_packets(data)
        return
    for endian in ("<", ">"):
        (m,) = struct.unpack(endian + "I", magic)
        if m in (0xA1B2C3D4, 0xA1B23C4D):
            break
    else:
        raise ValueError("not a pcap or pcapng file")
    linktype = struct.unpack(endian + "I", data[20:24])[0] & 0x0FFFFFFF
    pos = 24
    while pos + 16 <= len(data):
        incl = struct.unpack(endian + "I", data[pos + 8 : pos + 12])[0]
        yield linktype, data[pos + 16 : pos + 16 + incl]
        pos += 16 + incl


def _pcapng_packets(data: bytes) -> Iterator[tuple[int, bytes]]:
    endian = "<"
    linktypes: list[int] = []
    pos = 0
    while pos + 12 <= len(data):
        btype = struct.unpack(endian + "I", data[pos : pos + 4])[0]
        if btype == 0x0A0D0D0A:
            endian = "<" if data[pos + 8 : pos + 12] == b"\x4d\x3c\x2b\x1a" else ">"
            btype = 0x0A0D0D0A
            linktypes = []
        blen = struct.unpack(endian + "I", data[pos + 4 : pos + 8])[0]
        if blen < 12:
            raise ValueError("corrupt pcapng block")
        body = data[pos + 8 : pos + blen - 4]
        if btype == 1:  # Interface Description
            linktypes.append(struct.unpack(endian + "H", body[:2])[0])
        elif btype == 6:  # Enhanced Packet
            iface, _, _, incl = struct.unpack(endian + "IIII", body[:16])
            yield linktypes[iface], body[20 : 20 + incl]
        elif btype == 3:  # Simple Packet
            incl = struct.unpack(endian + "I", body[:4])[0]
            yield linktypes[0], body[4 : 4 + incl]
        pos += blen


def _ip_payload(linktype: int, frame: bytes) -> bytes | None:
    """The IP packet inside a link-layer frame, or None."""
    if linktype == 1:  # Ethernet, maybe VLAN-tagged
        ethertype, pos = struct.unpack(">H", frame[12:14])[0], 14
        while ethertype in (0x8100, 0x88A8):
            ethertype, pos = struct.unpack(">H", frame[pos + 2 : pos + 4])[0], pos + 4
        return frame[pos:] if ethertype in (0x0800, 0x86DD) else None
    if linktype == 113:  # Linux cooked (SLL)
        return frame[16:] if frame[14:16] in (b"\x08\x00", b"\x86\xdd") else None
    if linktype == 276:  # Linux cooked v2 (SLL2)
        return frame[20:] if frame[0:2] in (b"\x08\x00", b"\x86\xdd") else None
    if linktype in (12, 101, 228, 229):  # raw IP
        return frame
    return None


def _segment(ip: bytes) -> Segment | None:
    version = ip[0] >> 4
    if version == 4:
        ihl = (ip[0] & 0x0F) * 4
        if ip[9] != 6:
            return None
        total = struct.unpack(">H", ip[2:4])[0] or len(ip)
        src, dst = _ipv4(ip[12:16]), _ipv4(ip[16:20])
        tcp = ip[ihl:total]
    elif version == 6:
        if ip[6] != 6:  # extension headers are not followed
            return None
        length = struct.unpack(">H", ip[4:6])[0]
        src, dst = _ipv6(ip[8:24]), _ipv6(ip[24:40])
        tcp = ip[40 : 40 + length]
    else:
        return None
    if len(tcp) < 20:
        return None
    sport, dport, seq = struct.unpack(">HHI", tcp[:8])
    offset = (tcp[12] >> 4) * 4
    return Segment((src, sport), (dst, dport), seq, tcp[offset:])


def _ipv4(raw: bytes) -> str:
    return ".".join(str(b) for b in raw)


def _ipv6(raw: bytes) -> str:
    return ":".join(f"{a:x}" for a in struct.unpack(">8H", raw))


def _streams(data: bytes) -> dict[tuple, bytes]:
    """The reassembled bytes of every TCP direction that carried data."""
    segments: dict[tuple, list[Segment]] = defaultdict(list)
    for linktype, frame in _packets(data):
        ip = _ip_payload(linktype, frame)
        seg = _segment(ip) if ip else None
        if seg is not None and seg.payload:
            segments[(seg.src, seg.dst)].append(seg)
    streams = {}
    for key, segs in segments.items():
        base = segs[0].seq
        out = bytearray()
        # Sort by position relative to the first segment (wraps at 2**32);
        # retransmissions and overlaps only add what is new.
        for seg in sorted(segs, key=lambda s: (s.seq - base) % 2**32):
            start = (seg.seq - base) % 2**32
            if start + len(seg.payload) <= len(out):
                continue  # a retransmission of bytes already there
            if start > len(out):
                out.extend(b"\0" * (start - len(out)))  # a segment the capture lost
            del out[start:]
            out += seg.payload
        streams[key] = bytes(out)
    return streams


# --- HTTP --------------------------------------------------------------------


@dataclass
class Message:
    start: str
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""


def _messages(stream: bytes) -> list[Message]:
    messages = []
    pos = 0
    while pos < len(stream):
        end = stream.find(b"\r\n\r\n", pos)
        if end < 0:
            break
        lines = stream[pos:end].decode("latin-1").split("\r\n")
        headers = {}
        for line in lines[1:]:
            name, _, value = line.partition(":")
            headers[name.strip().title()] = value.strip()
        pos = end + 4
        if headers.get("Transfer-Encoding", "").lower() == "chunked":
            body = bytearray()
            while True:
                eol = stream.find(b"\r\n", pos)
                if eol < 0:
                    break
                size = int(stream[pos:eol].split(b";")[0] or b"0", 16)
                body += stream[eol + 2 : eol + 2 + size]
                pos = eol + 2 + size + 2
                if size == 0:
                    break
            body = bytes(body)
        else:
            length = int(headers.get("Content-Length", "0") or 0)
            body, pos = stream[pos : pos + length], pos + length
        messages.append(Message(lines[0], headers, body))
    return messages


@dataclass
class Exchange:
    request: Message
    response: Message

    @property
    def method(self) -> str:
        return self.request.start.split(" ", 1)[0]

    @property
    def resource(self) -> str:
        parts = self.request.start.split(" ")
        return parts[1] if len(parts) > 1 else ""

    @property
    def status(self) -> str:
        parts = self.response.start.split(" ", 2)
        return parts[1] if len(parts) > 1 else ""


def exchanges(data: bytes, port: int = 80) -> list[Exchange]:
    """Every request to `port` paired with its answer, in order per connection."""
    streams = _streams(data)
    result = []
    for (src, dst), raw in streams.items():
        if dst[1] != port:
            continue
        requests = _messages(raw)
        responses = _messages(streams.get((dst, src), b""))
        result.extend(Exchange(q, r) for q, r in zip(requests, responses, strict=False))
    return result


# --- Checking ----------------------------------------------------------------


def _signature(header: str) -> bytes | None:
    """The 32 signature bytes of a "MieleH256 GROUPID:HEX" header, or None."""
    _, _, sig_hex = header.partition(":")
    sig_hex = sig_hex.strip()
    if len(sig_hex) % 2:
        sig_hex = "0" + sig_hex
    try:
        sig = binascii.a2b_hex(sig_hex)
    except (binascii.Error, ValueError):
        return None
    return sig if len(sig) == 32 else None


def _decrypt(body: bytes, sig: bytes, key: bytes) -> bytes | None:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    if not body or len(body) % 16:
        return None
    decryptor = Cipher(algorithms.AES(key[: len(key) // 2]), modes.CBC(sig[:16])).decryptor()
    return decryptor.update(body) + decryptor.finalize()


def _matches(key: bytes, canonical: bytes, sig: bytes) -> bool:
    return hmac.compare_digest(hmac.new(key, canonical, hashlib.sha256).digest(), sig)


def request_verifies(ex: Exchange, key: bytes) -> bool | None:
    """Whether Home Assistant's own signed request verifies with `key`;
    None when it is not signed."""
    sig = _signature(ex.request.headers.get("Authorization", ""))
    if sig is None:
        return None
    host = ex.request.headers.get("Host", "")
    body = _decrypt(ex.request.body, sig, key) or b""
    for h in {host, host.rsplit(":", 1)[0]}:
        canonical = (
            f"{ex.method.upper()}\n{h}/{ex.resource.lstrip('/')}\n"
            f"{ex.request.headers.get('Content-Type', '')}\n{ACCEPT}\n"
            f"{ex.request.headers.get('Date', '')}\n"
        ).encode() + body
        if _matches(key, canonical, sig):
            return True
    return False


def _bodies(ex: Exchange, sig: bytes, key: bytes) -> dict[str, bytes]:
    plain = _decrypt(ex.response.body, sig, key)
    bodies = {"encrypted": ex.response.body, "empty": b""}
    if plain is not None:
        bodies = {"padded": plain, "unpadded": plain.rstrip(b"\x20"), **bodies}
    return bodies


def _optional(label: str, value: str) -> dict[str, str]:
    return {label: value, f"no-{label}": ""}


def answer_forms(ex: Exchange, sig: bytes, key: bytes) -> Iterator[tuple[str, bytes]]:
    """(label, canonical bytes) of every form tried for one answer."""
    req, resp = ex.request.headers, ex.response.headers
    reason = ex.response.start.split(" ", 2)[2] if ex.response.start.count(" ") >= 2 else ""
    statuses = {"status": ex.status, "status+reason": f"{ex.status} {reason}".strip()}
    ctypes = {
        "ctype": resp.get("Content-Type", ""),
        "request-ctype": req.get("Content-Type", ""),
        "no-ctype": "",
    }
    dates = {"date": resp.get("Date", ""), "request-date": req.get("Date", "")}
    bodies = _bodies(ex, sig, key)
    for (sl, s), (cl, c), (dl, d), (bl, b) in itertools.product(
        statuses.items(), ctypes.items(), dates.items(), bodies.items()
    ):
        yield f"answer: {sl},{cl},{dl},{bl}", f"{s}\n{c}\n{d}\n".encode() + b

    host = req.get("Host", "")
    hosts = {"host": host, "host-no-port": host.rsplit(":", 1)[0]}
    resources = {"path": ex.resource.lstrip("/"), "path-no-query": ex.resource.split("?")[0].lstrip("/")}
    accepts = {
        "accept": resp.get("Accept", "") or req.get("Accept", ""),
        "miele-accept": ACCEPT,
        "no-accept": "",
    }
    for (hl, h), (rl, r), (cl, c), (al, a), (dl, d), (bl, b) in itertools.product(
        hosts.items(),
        resources.items(),
        ctypes.items(),
        accepts.items(),
        dates.items(),
        bodies.items(),
    ):
        canonical = f"{ex.method.upper()}\n{h}/{r}\n{c}\n{a}\n{d}\n".encode() + b
        yield f"request-style: {hl},{rl},{cl},{al},{dl},{bl}", canonical


def answer_form(ex: Exchange, key: bytes) -> str:
    """The label of the form an answer's signature matches, "unsigned",
    "unreadable signature", or "no form matched"."""
    header = ex.response.headers.get("X-Signature", "")
    if not header:
        return "unsigned"
    sig = _signature(header)
    if sig is None:
        return "unreadable signature"
    seen = set()
    for label, canonical in answer_forms(ex, sig, key):
        if canonical in seen:  # same bytes under another label (e.g. empty headers)
            continue
        seen.add(canonical)
        if _matches(key, canonical, sig):
            return label
    return "no form matched"


def body_decrypts(ex: Exchange, key: bytes) -> bool:
    """Whether the answer decrypts to JSON with the signature as IV: shows
    the key and the IV rule are right, whatever the signature form."""
    sig = _signature(ex.response.headers.get("X-Signature", ""))
    plain = _decrypt(ex.response.body, sig, key) if sig else None
    if plain is None:
        return False
    try:
        json.loads(plain.rstrip(b"\x20\0").decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False
    return True


def _kind(resource: str) -> str:
    """The resource with its serial number shortened: /Devices/…1234/State."""
    path = resource.split("?")[0]
    return _FAB.sub(lambda m: f"/Devices/…{m.group(1)[-4:]}", path)


def report(data: bytes, key: bytes, port: int = 80) -> tuple[str, int]:
    """The text to print and the exit code."""
    found = exchanges(data, port)
    if not found:
        return (
            f"No HTTP exchange on port {port} in the capture. Capture with -s 0, "
            "between Home Assistant and the appliance, while it is polled.",
            2,
        )
    lines = [f"{len(found)} request/answer pairs found."]

    requests = Counter(request_verifies(ex, key) for ex in found)
    if requests[True] == 0 and requests[False]:
        lines.append(
            f"Key check: none of Home Assistant's {requests[False]} signed requests "
            "verify with this key. It is the wrong key (another config entry or "
            "keys.yaml endpoint?); nothing below would mean anything."
        )
        return "\n".join(lines), 1
    if requests[True]:
        lines.append(f"Key check: {requests[True]} of Home Assistant's signed requests verify. The key is right.")
    else:
        lines.append("Key check: no signed request from Home Assistant in the capture, so the key is unchecked.")

    answers = [ex for ex in found if ex.status == "200" and ex.response.body]
    other = len(found) - len(answers)
    if not answers:
        lines.append("No 200 answer with a body in the capture: nothing to check.")
        return "\n".join(lines), 2
    lines.append(
        f"\n{len(answers)} answers with a body"
        + (f" ({other} other exchanges, errors or empty, are not checked)" if other else "")
        + ":"
    )
    results: dict[str, Counter] = defaultdict(Counter)
    decrypts = Counter()
    for ex in answers:
        results[answer_form(ex, key)][_kind(ex.resource)] += 1
        decrypts[body_decrypts(ex, key)] += 1
    for form, kinds in sorted(results.items(), key=lambda kv: -sum(kv[1].values())):
        lines.append(f"  {sum(kinds.values()):4}  {form}")
        for kind, n in kinds.most_common():
            lines.append(f"          {n:4}  {kind}")
    signed = len(answers) - sum(results.get("unsigned", Counter()).values())
    if signed:
        lines.append(
            f"\n{decrypts[True]} of {signed} signed answers decrypt to JSON with the signature as IV."
        )
    lines.append(
        "\nMiele@LAN checks the form 'answer: status,ctype,date,padded' (or unpadded, "
        "or no-ctype). Share these lines if any other form, or 'no form matched', shows."
    )
    return "\n".join(lines), 0


# --- The household key -------------------------------------------------------


def _key_from_config_entries(path: Path, entry: str | None) -> str:
    entries = [
        e
        for e in json.loads(path.read_text())["data"]["entries"]
        if e.get("domain") == DOMAIN
    ]
    if entry:
        entries = [e for e in entries if entry in (e.get("entry_id"), e.get("title"))]
    if len(entries) != 1:
        names = ", ".join(f"{e.get('title')!r} ({e.get('entry_id')})" for e in entries)
        raise SystemExit(
            f"{len(entries)} Miele@LAN entries in {path}"
            + (f": {names}. Choose one with --entry." if entries else ".")
        )
    return entries[0]["data"]["group_key"]


def _key_from_keys_yaml(path: Path, endpoint: str | None) -> str:
    import yaml

    endpoints = (yaml.safe_load(path.read_text()) or {}).get("endpoints", {})
    if endpoint is None:
        if len(endpoints) != 1:
            raise SystemExit(f"{len(endpoints)} endpoints in {path}: choose one with --endpoint.")
        endpoint = next(iter(endpoints))
    return endpoints[endpoint]["groupKey"]


def group_key(args: argparse.Namespace) -> bytes:
    if args.config_entries:
        hex_key = _key_from_config_entries(Path(args.config_entries), args.entry)
    elif args.keys:
        hex_key = _key_from_keys_yaml(Path(args.keys), args.endpoint)
    elif os.environ.get("MIELE_GROUP_KEY"):
        hex_key = os.environ["MIELE_GROUP_KEY"]
    else:
        raise SystemExit("No key: pass --config-entries, --keys, or set MIELE_GROUP_KEY.")
    try:
        key = bytes.fromhex(hex_key.strip())
    except ValueError:
        raise SystemExit("The household key is not hex.") from None
    if len(key) != 64:
        raise SystemExit(f"The household key is {len(key)} bytes; a Miele group key is 64.")
    return key


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find out how your Miele appliances sign their answers, from a packet capture.",
    )
    parser.add_argument("capture", help="pcap or pcapng file (tcpdump -s 0 -w ...)")
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--config-entries",
        help="Home Assistant's .storage/core.config_entries (the key is read from the Miele@LAN entry)",
    )
    source.add_argument("--keys", help="keys.yaml written by miele_lan_provision.py")
    parser.add_argument("--entry", help="Miele@LAN entry id or title, if there are several")
    parser.add_argument("--endpoint", help="keys.yaml endpoint, if there are several")
    parser.add_argument("--port", type=int, default=80, help="appliance HTTP port (default %(default)s)")
    args = parser.parse_args(argv)
    key = group_key(args)
    text, code = report(Path(args.capture).read_bytes(), key, args.port)
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
