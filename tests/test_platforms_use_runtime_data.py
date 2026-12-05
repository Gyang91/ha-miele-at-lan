"""Every platform reads its coordinators from the entry's runtime data.

Upstream keeps the entry's state in `hass.data[DOMAIN][entry_id]`; this fork
keeps it on `entry.runtime_data` (runtime.py) and fills nothing in
`hass.data[DOMAIN]`. A platform ported from upstream as is would raise a
KeyError at setup, which no other test reaches.
"""
import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "custom_components" / "miele_lan"


def _setup_entry(path: Path) -> ast.AsyncFunctionDef | None:
    return next(
        (
            n for n in ast.parse(path.read_text()).body
            if isinstance(n, ast.AsyncFunctionDef) and n.name == "async_setup_entry"
        ),
        None,
    )


PLATFORMS = sorted(
    p for p in PACKAGE.glob("*.py") if p.name != "__init__.py" and _setup_entry(p)
)


@pytest.mark.parametrize("path", PLATFORMS, ids=lambda p: p.name)
def test_platform_setup_uses_runtime_data(path: Path) -> None:
    source = ast.unparse(_setup_entry(path))
    assert "hass.data" not in source
    # Directly, or through the shared helper that reads it (checked below).
    assert "runtime_data" in source or "async_setup_appliance_entities" in source


def test_shared_setup_helper_uses_runtime_data() -> None:
    tree = ast.parse((PACKAGE / "entity.py").read_text())
    helper = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "async_setup_appliance_entities"
    )
    source = ast.unparse(helper)
    assert "hass.data" not in source
    assert "entry.runtime_data" in source


def test_platforms_found() -> None:
    assert {p.name for p in PLATFORMS} >= {"number.py", "sensor.py", "switch.py"}
