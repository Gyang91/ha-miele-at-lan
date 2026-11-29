"""Stage 1 of checking push signatures: recorded, never enforced.

The appliance side is simulated with the same signing the integration uses
for its own requests (asyncmiele's build_auth_header). Whether real
appliances sign their pushes this way is what stage 1 finds out.
"""

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from asyncmiele.utils import crypto  # noqa: E402

from custom_components.miele_lan import diagnostics  # noqa: E402
from custom_components.miele_lan.push_listener import (  # noqa: E402
    MielePushListener,
    _miele_pad,
    push_signature_variant,
)

GROUP_ID = "AB" * 8
GROUP_KEY = "5A" * 64
PATH = "/Devices/000999000001/SuperVision/000123456789/State"
HOST = "192.0.2.10:18082"
CTYPE = "application/vnd.miele.v1+json; charset=utf-8"
ACCEPT = "application/vnd.miele.v1+json"
DATE = "Sat, 28 Nov 2026 23:00:00 GMT"
BODY = json.dumps({"Resource": "/State", "Content": {"Status": 5}}).encode()


def _signed_push(*, host: str = HOST, plain: bytes = BODY):
    """A push as an appliance would send it, signed like the integration signs."""
    padded = _miele_pad(plain)
    auth, iv = crypto.build_auth_header(
        method="PUT",
        host=host,
        resource=PATH,
        date=DATE,
        group_id=bytes.fromhex(GROUP_ID),
        group_key=bytes.fromhex(GROUP_KEY),
        content_type_header=CTYPE,
        accept_header=ACCEPT,
        body=padded,
    )
    gk = bytes.fromhex(GROUP_KEY)
    body = crypto.encrypt_payload(padded, gk[: len(gk) // 2], iv)
    headers = {
        "Host": HOST,
        "Content-Type": CTYPE,
        "Accept": ACCEPT,
        "Date": DATE,
        "Authorization": auth,
    }
    return headers, body, auth.split(":", 1)[1]


def _variant(headers, body, sig):
    return push_signature_variant(
        method="PUT", path_qs=PATH, headers=headers, body=body,
        group_key=GROUP_KEY, sig_hex=sig,
    )


def test_a_push_signed_like_our_requests_is_recognised() -> None:
    headers, body, sig = _signed_push()
    assert _variant(headers, body, sig) == "host,ctype,accept,padded"


def test_a_push_signed_without_the_port_names_that_form() -> None:
    headers, body, sig = _signed_push(host=HOST.rsplit(":", 1)[0])
    assert _variant(headers, body, sig) == "host-no-port,ctype,accept,padded"


def test_a_changed_header_or_signature_matches_nothing() -> None:
    headers, body, sig = _signed_push()
    assert _variant({**headers, "Date": "Sun, 29 Nov 2026 23:00:00 GMT"}, body, sig) is None
    assert _variant(headers, body, sig[:-2] + ("00" if sig[-2:] != "00" else "11")) is None


def _listener() -> MielePushListener:
    return MielePushListener(
        our_fab="000999000001", group_id=GROUP_ID, group_key=GROUP_KEY,
        host_ip="192.0.2.1", port=18082, on_push=lambda event: asyncio.sleep(0),
    )


def _request(headers):
    return SimpleNamespace(
        method="PUT", path=PATH, path_qs=PATH, headers=headers, match_info={}
    )


def test_results_are_counted_and_nothing_secret_is_kept() -> None:
    listener = _listener()
    headers, body, sig = _signed_push()

    listener._record_signature(_request(headers), headers, body, sig)
    listener._record_signature(_request(headers), {**headers, "Date": "x"}, body, sig)

    checks = listener.signature_checks
    assert checks["checked"] == 2
    assert checks["matched"] == {"host,ctype,accept,padded": 1}
    assert checks["unmatched"] == 1
    kept = json.dumps(checks)
    assert sig not in kept and GROUP_KEY not in kept and "Authorization" not in kept


def test_a_failing_check_never_raises() -> None:
    listener = _listener()
    listener._record_signature(_request({}), {}, b"not a multiple of 16", "zz")
    assert listener.signature_checks["checked"] == 0


def test_diagnostics_show_the_protocol_and_hide_every_secret() -> None:
    from custom_components.miele_lan.const import MieleAppliance

    coordinator = SimpleNamespace(
        device_type=MieleAppliance.WASHING_MACHINE,
        protocol_version=4,
        push_mode="push:active",
        data=SimpleNamespace(
            ident={
                "tech_type": "WWI860",
                "fab_number": "000000000042",
                "xkm_tech_type": "EK057",
                "xkm_fab_number": "000123",
                "xkm_release_version": "08.37",
                "protocol_version": 4,
                # What a pushed /Ident merges in, in the appliance's spelling.
                "DeviceIdentLabel": {"FabNumber": "000000000042", "TechType": "WWI860"},
                "XKMIdentLabel": {"FabNumber": "000000000043", "TechType": "EK057"},
            },
            state={"Status": 1, "ExtendedState": "00" * 67},
            dop2={},
            device_context={},
        ),
    )
    listener = _listener()
    entry = SimpleNamespace(
        data={
            "group_key": GROUP_KEY, "group_id": GROUP_ID, "ha_fab": "000999000001",
            "static_ips": {"000000000042": "192.0.2.20"}, "flow_kind": "cloud",
            "devices": [{"fabNr": "000000000042"}],
        },
        options={"static_ips": {"000000000042": "192.0.2.20"}},
        runtime_data=SimpleNamespace(
            coordinators={"000000000042": coordinator}, listener=listener
        ),
    )

    headers, body, sig = _signed_push()
    request = SimpleNamespace(
        method="PUT", path=PATH, path_qs=PATH, headers=headers,
        match_info={"peerfab": "000000000042"},
    )
    listener._record_signature(request, headers, body, sig)
    listener._record_signature(request, {**headers, "Date": "x"}, body, sig)

    result = asyncio.run(diagnostics.async_get_config_entry_diagnostics(None, entry))

    (appliance,) = result["appliances"]
    assert appliance["protocol_version"] == 4
    assert appliance["ident"]["xkm_tech_type"] == "EK057"
    assert appliance["extended_state_length"] == 67
    assert appliance["ident"]["DeviceIdentLabel"]["TechType"] == "WWI860"
    checks = result["push_signature_checks"]
    assert checks["checked"] == 2
    assert checks["by_appliance"] == [
        {
            "appliance": "WASHING_MACHINE",
            "matched": 1,
            "unmatched": 1,
            # Recorded directly, not through the handler: no trust decision yet.
            "enforced": False,
            "exempt": False,
            "rejected": {},
        }
    ]
    assert "<fab>" in checks["last_unmatched"]["path"]
    text = json.dumps(result)
    for secret in (GROUP_KEY, GROUP_ID, "000000000042", "000000000043", "000123", "000999000001"):
        assert secret not in text
