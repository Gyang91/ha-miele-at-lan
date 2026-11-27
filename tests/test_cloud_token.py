"""No Miele cloud token is stored or renewed.

A refresh token used to be stored and renewed every 50 minutes, although
nothing at runtime uses the cloud: the GroupKey is fetched once, at setup.
"""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import custom_components.miele_lan as integration  # noqa: E402
from custom_components.miele_lan.cloud import GroupKey  # noqa: E402
from custom_components.miele_lan.config_flow import MieleLanConfigFlow  # noqa: E402
from custom_components.miele_lan.const import (  # noqa: E402
    CONF_GROUP_ID,
    CONF_REFRESH_TOKEN,
)


class _Entry:
    entry_id = "entry"

    def __init__(self) -> None:
        self.data = {"flow_kind": "cloud", CONF_GROUP_ID: "00" * 8}
        self.options = {}


class _ConfigEntries:
    def __init__(self) -> None:
        self.updates: list[dict] = []

    def async_update_entry(self, entry, *, data) -> None:
        self.updates.append(data)
        entry.data = data


class _Hass:
    def __init__(self) -> None:
        self.config_entries = _ConfigEntries()


def test_setup_drops_a_stored_refresh_token() -> None:
    hass = _Hass()
    entry = _Entry()
    entry.data = {**entry.data, CONF_REFRESH_TOKEN: "secret"}

    integration._drop_refresh_token(hass, entry)

    assert CONF_REFRESH_TOKEN not in entry.data
    assert entry.data[CONF_GROUP_ID] == "00" * 8


def test_setup_leaves_an_entry_without_a_token_untouched() -> None:
    hass = _Hass()

    integration._drop_refresh_token(hass, _Entry())

    assert hass.config_entries.updates == []


def test_token_refresh_loop_is_gone() -> None:
    assert not hasattr(integration, "_token_refresh_loop")


def _flow(monkeypatch) -> MieleLanConfigFlow:
    flow = MieleLanConfigFlow()

    async def _groupkey(*_a, **_k):
        return GroupKey(group_id="AB" * 8, group_key="CD" * 64, devices=[], region="eu")

    async def _no_lan_groups(self):
        return set()

    async def _unique_id(self, *_a, **_k):
        return None

    import custom_components.miele_lan.config_flow as config_flow

    monkeypatch.setattr(config_flow, "fetch_groupkey", _groupkey)
    # Home Assistant's shared HTTP session; no Home Assistant runs here.
    monkeypatch.setattr(config_flow, "async_get_clientsession", lambda hass: object())
    monkeypatch.setattr(MieleLanConfigFlow, "_lan_group_ids", _no_lan_groups)
    monkeypatch.setattr(MieleLanConfigFlow, "async_set_unique_id", _unique_id)
    monkeypatch.setattr(
        MieleLanConfigFlow, "_abort_if_unique_id_configured", lambda self, **_k: None
    )
    monkeypatch.setattr(
        MieleLanConfigFlow,
        "async_create_entry",
        lambda self, *, title, data: {"type": "create_entry", "data": data},
    )
    return flow


def test_pasted_token_needs_only_the_access_token_and_is_not_stored(monkeypatch) -> None:
    flow = _flow(monkeypatch)

    result = asyncio.run(
        flow.async_step_cloud_tokens({"country": "de", "access_token": "access"})
    )

    assert result["type"] == "create_entry"
    assert CONF_REFRESH_TOKEN not in result["data"]
    assert "access" not in result["data"].values()


def test_paste_token_form_does_not_ask_for_a_refresh_token(monkeypatch) -> None:
    flow = _flow(monkeypatch)
    monkeypatch.setattr(
        MieleLanConfigFlow,
        "async_show_form",
        lambda self, *, step_id, data_schema, errors: {"schema": data_schema},
    )

    result = asyncio.run(flow.async_step_cloud_tokens())

    assert [str(key) for key in result["schema"].schema] == ["country", "access_token"]
