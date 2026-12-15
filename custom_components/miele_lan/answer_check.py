"""Checking the signature of an appliance's answers to our requests.

An answer is decrypted with the household key, but nothing proves it came
from the appliance: one without an X-Signature header is even taken as plain
text. So anything on the LAN that answered in the appliance's place (a
spoofed address, a man in the middle) could show a state the appliance never
reported.

How appliances sign their answers is not confirmed by a real appliance yet.
The integration signs its own answers to them (push_listener._sign_and_encrypt)
over "STATUS\\ncontent-type\\ndate\\n" + body, which they accept, so that form
is tried, with and without the Content-Type and the body padding. The result
is only counted, per appliance and per kind of answer, for the diagnostics:
an answer is never refused. 1.32.0-1.33.0 refused them once an appliance had
earned trust, and an appliance whose answers of one kind verify and of
another do not would then lose the other kind. Refusing comes back only once
real captures show which forms hold, for every kind; until then this guard
cannot break an appliance. tools/check_answer_signature.py finds the real form
from a packet capture.

Only a 200 answer with a body, to a request for one appliance
(/Devices/<fab>/...), is checked.
"""

from __future__ import annotations

import binascii
import hashlib
import hmac
import logging
import re
from collections.abc import Mapping

from .transport import _decrypt

_LOGGER = logging.getLogger(__name__)

_APPLIANCE_RESOURCE = re.compile(r"^/Devices/(\d{12})/([^/?]*)")


def answer_signature_variant(
    *,
    status: int,
    headers: Mapping[str, str],
    padded: bytes,
    group_key: bytes,
    sig: bytes,
) -> str | None:
    """Return the label of the canonical form the signature matches, or None."""
    date = headers.get("Date", "")
    for ctype_label, ctype in (("ctype", headers.get("Content-Type", "")), ("no-ctype", "")):
        for body_label, body in (("padded", padded), ("unpadded", padded.rstrip(b"\x20"))):
            canonical = f"{status}\n{ctype}\n{date}\n".encode("utf-8") + body
            expected = hmac.new(group_key, canonical, hashlib.sha256).digest()
            if hmac.compare_digest(expected, sig):
                return f"{ctype_label},{body_label}"
    return None


def answer_kind(segment: str) -> str:
    """The kind of answer, from the first path segment after the serial
    number: "State", "Ident", "DOP2", ... Kinds may be signed differently."""
    return segment or "Device"


class AnswerGuard:
    """Checks the answers of every appliance of one entry, and only counts.

    `checks` holds, per appliance by fab number and per kind of answer, how
    many matched each form, "mismatched" or "unsigned".
    """

    def __init__(self, group_key: bytes) -> None:
        self._group_key = group_key
        self.checks: dict[str, dict[str, dict[str, int]]] = {}

    def check(
        self, resource: str, status: int, headers: Mapping[str, str], raw: bytes
    ) -> None:
        """Count how this answer's signature checks out. Never raises: the
        answer is used whatever the result."""
        match = _APPLIANCE_RESOURCE.match(resource)
        if match is None or status != 200 or not raw:
            return
        fab, kind = match.group(1), answer_kind(match.group(2))
        sig_header = headers.get("X-Signature") or ""
        if ":" in sig_header:
            try:
                sig_hex = sig_header.split(":", 1)[1]
                if len(sig_hex) % 2:
                    sig_hex = "0" + sig_hex
                sig = binascii.a2b_hex(sig_hex)
                variant = answer_signature_variant(
                    status=status,
                    headers=headers,
                    padded=_decrypt(raw, sig, self._group_key),
                    group_key=self._group_key,
                    sig=sig,
                )
            except Exception as err:  # noqa: BLE001 - never raised from here
                # Not a signature that could match (wrong length, not hex).
                _LOGGER.debug("[%s] answer signature could not be checked: %s", fab, err)
                variant = None
            label = variant or "mismatched"
        else:
            label = "unsigned"
        counts = self.checks.setdefault(fab, {}).setdefault(kind, {})
        counts[label] = counts.get(label, 0) + 1
        if counts[label] == 1:
            _LOGGER.debug("[%s] %s answers: first one %s", fab, kind, label)
