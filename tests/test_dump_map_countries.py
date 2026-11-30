"""`tools/dump_map_countries.py --check`, run offline against a faked probe.

The check imports names from cloud.py inside the function, so a missing name
only shows when it runs. The Upstream sync once took a commit that imported
IMPORTER_REGION_BY_COUNTRY without the commit that adds it; this catches that.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location(
    "dump_map_countries", ROOT / "tools" / "dump_map_countries.py"
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

from custom_components.miele_lan.cloud import (  # noqa: E402
    CONSUMER_CLIENT_IDS,
    GIGYA_DC_BY_COUNTRY,
)


def _live_rows() -> list[tuple[str, str, str]]:
    """What MAP would answer today if cloud.py is up to date.

    Importer countries have no MAP tenant and no Gigya data centre entry.
    """
    return [
        (cc, GIGYA_DC_BY_COUNTRY[cc], cid)
        for cc, cid in sorted(CONSUMER_CLIENT_IDS.items())
        if cc in GIGYA_DC_BY_COUNTRY
    ]


def test_check_finds_no_drift_when_cloud_py_matches_map() -> None:
    assert tool.check(_live_rows()) == 0


def test_check_reports_a_changed_client_id() -> None:
    rows = _live_rows()
    cc, dc, _ = rows[0]
    rows[0] = (cc, dc, "changed-client-id")
    assert tool.check(rows) == 1
