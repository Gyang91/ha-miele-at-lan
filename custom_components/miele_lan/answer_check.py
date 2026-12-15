"""Checking the signature of an appliance's answers to our requests.

An answer was decrypted with the household key, but its signature was never
checked, and one without an X-Signature header was taken as plain text. So
anything on the LAN that answered in the appliance's place (a spoofed
address, a man in the middle) could show a state the appliance never
reported, without the key.

How appliances sign their answers is not confirmed by a capture yet. The
integration signs its own answers to them (push_listener._sign_and_encrypt)
over "STATUS\\ncontent-type\\ndate\\n" + body, which they accept, so that form
is tried, with and without the Content-Type and the body padding, and the
form that matched is counted for the diagnostics. Acting on the result goes
through the same PushTrust rules as pushes: an appliance is only checked
once TRUST_AFTER answers in a row verified, remembered across restarts. If
the form is wrong, nothing ever verifies and nothing is ever rejected.
tools/check_answer_signature.py finds the real form from a packet capture.

Only a 200 answer with a body, to a request for one appliance
(/Devices/<fab>/...), is checked. Error answers are not: a forged 404 can
make a read give up, but cannot show a false state.
"""

from __future__ import annotations

import binascii
import hashlib
import hmac
import logging
import re
from collections.abc import Mapping
from typing import Any

from .push_trust import PushTrust
from .transport import ParseError, _decrypt

_LOGGER = logging.getLogger(__name__)

_APPLIANCE_RESOURCE = re.compile(r"^/Devices/(\d{12})/")


class UnverifiedAnswerError(ParseError):
    """An answer from a trusted appliance whose signature does not verify."""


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


class AnswerGuard:
    """Checks the answers of every appliance of one entry.

    `trust` decides per appliance, by fab number, whether an answer is used;
    `checks` counts the results for the diagnostics.
    """

    def __init__(self, group_key: bytes, trust: PushTrust) -> None:
        self._group_key = group_key
        self.trust = trust
        self.checks: dict[str, dict[str, Any]] = {}

    def check(
        self, resource: str, status: int, headers: Mapping[str, str], raw: bytes
    ) -> None:
        """Raise UnverifiedAnswerError if this answer must not be used.

        Until the appliance has earned trust, nothing is raised, whatever
        the result, so an appliance that signs differently never loses an
        answer.
        """
        match = _APPLIANCE_RESOURCE.match(resource)
        if match is None or status != 200 or not raw:
            return
        fab = match.group(1)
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
                # Not a signature that could match (wrong length, not hex):
                # not verified, like a mismatch. Such an answer could not be
                # decrypted either.
                _LOGGER.debug("[%s] answer signature could not be checked: %s", fab, err)
                sig_hex, variant = "", None
            label = variant or "mismatched"
        else:
            sig_hex, variant, label = "", None, "unsigned"
        counts = self.checks.setdefault(fab, {})
        counts[label] = counts.get(label, 0) + 1
        if variant is None:
            _LOGGER.debug("[%s] answer to %s is %s", fab, resource, label)
        if self.trust.check(fab, verified=variant is not None, signature=sig_hex):
            raise UnverifiedAnswerError(
                f"answer for {resource} is {label}; not used (signature check)"
            )
