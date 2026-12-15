"""`tools/check_answer_signature.py`: reads a capture and names the form an
appliance's answers are signed with, without the key leaving the machine.

Captures are built here byte by byte: Home Assistant's request is signed with
the integration's own sign_request, the answer the way the integration signs
its answers to the appliances (or a request-style form, to show another form
is found and named).
"""

import hashlib
import hmac
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest

from custom_components.miele_lan.push_listener import (
    MIELE_CONTENT_TYPE,
    _miele_pad,
    _sign_and_encrypt,
)
from custom_components.miele_lan.transport import ACCEPT, encrypt, sign_request

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_answer_signature", ROOT / "tools" / "check_answer_signature.py"
)
tool = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = tool  # its dataclasses look their module up
_spec.loader.exec_module(tool)

GROUP_ID = "AB" * 8
GROUP_KEY = "5A" * 64
KEY = bytes.fromhex(GROUP_KEY)
FAB = "000123456789"
HA, APPLIANCE = ("192.0.2.10", 50000), ("192.0.2.41", 80)
DATE = "Tue, 15 Dec 2026 21:00:00 GMT"
BODY = b'{"Status":5,"ProgramID":1}'


# ------------------------------------------------------------ building captures
def _request(resource: str = f"/Devices/{FAB}/State", date: str = DATE) -> bytes:
    auth, _ = sign_request(
        "GET", "192.0.2.41", resource, date, bytes.fromhex(GROUP_ID), KEY
    )
    return (
        f"GET {resource} HTTP/1.1\r\nHost: 192.0.2.41\r\nAccept: {ACCEPT}\r\n"
        f"Date: {date}\r\nAuthorization: {auth}\r\n\r\n"
    ).encode()


def _answer(body: bytes = BODY, *, signed: str = "answer", date: str = DATE) -> bytes:
    headers = f"Content-Type: {MIELE_CONTENT_TYPE}\r\nDate: {date}\r\n"
    if signed == "answer":
        raw, sig = _sign_and_encrypt(
            status=200, content_type=MIELE_CONTENT_TYPE, date=date,
            body_bytes=body, group_id=GROUP_ID, group_key=GROUP_KEY,
        )
        headers += f"X-Signature: {sig}\r\n"
    elif signed == "request-style":
        padded = _miele_pad(body)
        canonical = (
            f"GET\n192.0.2.41/Devices/{FAB}/State\n{MIELE_CONTENT_TYPE}\n{ACCEPT}\n{date}\n"
        ).encode() + padded
        digest = hmac.new(KEY, canonical, hashlib.sha256).digest()
        raw = encrypt(padded, KEY[:32], digest[:16])
        headers += f"X-Signature: MieleH256 {GROUP_ID}:{digest.hex().upper()}\r\n"
    else:
        raw = body
    return f"HTTP/1.1 200 OK\r\n{headers}Content-Length: {len(raw)}\r\n\r\n".encode() + raw


def _tcp(src, dst, seq: int, payload: bytes) -> bytes:
    tcp = struct.pack(">HHIIBBHHH", src[1], dst[1], seq, 0, 5 << 4, 0x18, 65535, 0, 0)
    ip = struct.pack(
        ">BBHHHBBH4s4s", 0x45, 0, 20 + len(tcp) + len(payload), 0, 0, 64, 6, 0,
        bytes(map(int, src[0].split("."))), bytes(map(int, dst[0].split("."))),
    )
    return ip + tcp + payload


def _ethernet(packet: bytes) -> bytes:
    return b"\x02" * 6 + b"\x04" * 6 + b"\x08\x00" + packet


def _sll(packet: bytes) -> bytes:
    return struct.pack(">HHH8sH", 0, 1, 6, b"\0" * 8, 0x0800) + packet


def _sll2(packet: bytes) -> bytes:
    return struct.pack(">HHIHBB8s", 0x0800, 0, 1, 1, 0, 6, b"\0" * 8) + packet


def _pcap(frames: list[bytes], linktype: int = 1) -> bytes:
    out = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, linktype)
    for frame in frames:
        out += struct.pack("<IIII", 0, 0, len(frame), len(frame)) + frame
    return out


def _pcapng(frames: list[bytes]) -> bytes:
    def block(btype: int, body: bytes) -> bytes:
        body += b"\0" * (-len(body) % 4)
        return struct.pack("<II", btype, len(body) + 12) + body + struct.pack("<I", len(body) + 12)

    out = block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    out += block(1, struct.pack("<HHI", 1, 0, 0))
    for frame in frames:
        out += block(6, struct.pack("<IIIII", 0, 0, 0, len(frame), len(frame)) + frame)
    return out


def _conversation(*pairs: tuple[bytes, bytes], split: bool = False, link=_ethernet) -> list[bytes]:
    """Frames of one keep-alive connection carrying `pairs`. With `split`,
    every answer goes out in two segments, the first one sent twice."""
    frames, up, down = [], 1000, 7000
    for request, answer in pairs:
        frames.append(link(_tcp(HA, APPLIANCE, up, request)))
        up += len(request)
        if split:
            half = len(answer) // 2
            first = link(_tcp(APPLIANCE, HA, down, answer[:half]))
            frames += [first, first, link(_tcp(APPLIANCE, HA, down + half, answer[half:]))]
        else:
            frames.append(link(_tcp(APPLIANCE, HA, down, answer)))
        down += len(answer)
    return frames


def _report(capture: bytes, key: bytes = KEY) -> tuple[str, int]:
    return tool.report(capture, key)


# ------------------------------------------------------------ reading
def test_our_answer_form_is_named_and_the_key_checked() -> None:
    text, code = _report(_pcap(_conversation((_request(), _answer()))))

    assert code == 0
    assert "Key check: 1 of Home Assistant's signed requests verify." in text
    assert "1  answer: status,ctype,date,padded" in text
    assert "1 of 1 signed answers decrypt to JSON" in text
    assert FAB not in text  # serials are shortened
    assert "/Devices/…6789/State" in text


def test_another_form_is_found_and_named() -> None:
    text, code = _report(_pcap(_conversation((_request(), _answer(signed="request-style")))))

    assert code == 0
    assert "request-style: host,path,ctype,accept,date,padded" in text


def test_split_and_retransmitted_answers_are_reassembled_on_one_connection() -> None:
    capture = _pcap(
        _conversation(
            (_request(), _answer()),
            (_request(f"/Devices/{FAB}/Ident"), _answer(b'{"DeviceType":1}')),
            split=True,
        )
    )

    text, _ = _report(capture)

    assert "2 request/answer pairs found." in text
    assert "2  answer: status,ctype,date,padded" in text
    assert "/Devices/…6789/Ident" in text


@pytest.mark.parametrize(
    "capture",
    [
        _pcapng(_conversation((_request(), _answer()))),
        _pcap(_conversation((_request(), _answer()), link=_sll), linktype=113),
        _pcap(_conversation((_request(), _answer()), link=_sll2), linktype=276),
    ],
    ids=["pcapng", "linux-any", "linux-any-v2"],
)
def test_pcapng_and_linux_any_captures_are_read(capture) -> None:
    text, code = _report(capture)

    assert code == 0
    assert "answer: status,ctype,date,padded" in text


def test_unsigned_answers_are_counted() -> None:
    text, _ = _report(_pcap(_conversation((_request(), _answer(signed="none")))))

    assert "1  unsigned" in text


def test_a_wrong_key_is_named_instead_of_judging_the_answers() -> None:
    text, code = _report(_pcap(_conversation((_request(), _answer()))), key=b"\x01" * 64)

    assert code == 1
    assert "It is the wrong key" in text
    assert "no form matched" not in text


def test_an_empty_capture_says_so() -> None:
    text, code = _report(_pcap([]))

    assert code == 2
    assert "No HTTP exchange on port 80" in text


# ------------------------------------------------------------ the key
def _config_entries(tmp_path, *entries) -> Path:
    path = tmp_path / "core.config_entries"
    path.write_text(json.dumps({"data": {"entries": list(entries)}}))
    return path


def _entry(entry_id: str, key: str = GROUP_KEY) -> dict:
    return {"domain": "miele_lan", "entry_id": entry_id, "title": entry_id, "data": {"group_key": key}}


def test_the_key_is_read_from_home_assistants_config_entries(tmp_path, capsys) -> None:
    capture = tmp_path / "miele.pcap"
    capture.write_bytes(_pcap(_conversation((_request(), _answer()))))
    entries = _config_entries(tmp_path, _entry("one"), {"domain": "other", "data": {}})

    code = tool.main([str(capture), "--config-entries", str(entries)])

    out = capsys.readouterr().out
    assert code == 0
    assert "answer: status,ctype,date,padded" in out
    assert GROUP_KEY not in out


def test_several_entries_need_choosing(tmp_path) -> None:
    entries = _config_entries(tmp_path, _entry("one"), _entry("two", "00" * 64))

    with pytest.raises(SystemExit, match="Choose one with --entry"):
        tool.main(["x.pcap", "--config-entries", str(entries)])
    assert tool.group_key(
        tool.argparse.Namespace(config_entries=str(entries), entry="one", keys=None, endpoint=None)
    ) == KEY


def test_a_key_that_is_not_a_group_key_is_refused(monkeypatch) -> None:
    monkeypatch.setenv("MIELE_GROUP_KEY", "AB" * 16)

    with pytest.raises(SystemExit, match="16 bytes"):
        tool.main(["x.pcap"])
