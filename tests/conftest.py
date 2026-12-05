"""Shared test fixtures."""

import sys
from functools import partial
from pathlib import Path

import pytest
from homeassistant.helpers import frame

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from custom_components.miele_lan import addresses  # noqa: E402
from tests.support import make_coordinator  # noqa: E402


class _MemoryStore:
    """Home Assistant's Store, kept in a dict: tests run without a config dir."""

    def __init__(self, files: dict, key: str) -> None:
        self._files = files
        self._key = key

    async def async_load(self):
        return self._files.get(self._key)

    async def async_save(self, data) -> None:
        self._files[self._key] = data

    async def async_remove(self) -> None:
        self._files.pop(self._key, None)


@pytest.fixture(autouse=True)
def stored_addresses(monkeypatch) -> dict:
    """The remembered appliance addresses, as stored: {storage key: {fab: ip}}.

    Every test gets a fresh, empty store; nothing is written to disk.
    """
    files: dict = {}
    monkeypatch.setattr(
        addresses, "Store", lambda hass, version, key: _MemoryStore(files, key)
    )
    return files


def remembered_key(entry_id: str) -> str:
    return f"miele_lan.{entry_id}.addresses"


@pytest.fixture
def report_usage_ignored(monkeypatch):
    """MieleLanCoordinator leaves config_entry to DataUpdateCoordinator's
    ContextVar fallback, which calls frame.report_usage. Outside a running HA
    the frame helper is not set up and that call raises RuntimeError."""
    monkeypatch.setattr(frame, "report_usage", lambda *args, **kwargs: None)


@pytest.fixture
def new_coordinator(tmp_path, report_usage_ignored):
    """`make_coordinator` bound to this test's tmp_path as HA config dir."""
    return partial(make_coordinator, tmp_path)
