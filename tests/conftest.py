"""Shared test fixtures."""

import sys
from functools import partial
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from custom_components.miele_lan import addresses, push_trust  # noqa: E402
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
    """What the integration stores, by storage key: the remembered appliance
    addresses ({fab: ip}) and the appliances whose pushes are trusted ([fab]).

    Every test gets a fresh, empty store; nothing is written to disk.
    """
    files: dict = {}
    for module in (addresses, push_trust):
        monkeypatch.setattr(
            module, "Store", lambda hass, version, key: _MemoryStore(files, key)
        )
    return files


def remembered_key(entry_id: str) -> str:
    return f"miele_lan.{entry_id}.addresses"


@pytest.fixture
def new_coordinator(tmp_path):
    """`make_coordinator` bound to this test's tmp_path as HA config dir."""
    return partial(make_coordinator, tmp_path)
