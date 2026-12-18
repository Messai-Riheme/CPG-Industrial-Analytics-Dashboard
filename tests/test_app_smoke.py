"""Smoke tests: every dashboard page runs without exception on the real processed
data, for several filter combinations (including empty and no-data selections).
The full app (navigation + global filter bar) is driven through Streamlit's AppTest."""
from datetime import date

import pytest

from src import config

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

PAGES = ["executive", "production", "operations", "quality", "explorer", "methodology", "diagnostics"]
# (systems, period preset, custom range)
SCENARIOS = {
    "all": (["A", "B", "300A"], "Full period", None),
    "b_only_q1": (["B"], "Q1 2026", None),
    "300a_only_q4": (["300A"], "Q4 2025", None),
    "no_data_window": (["B"], "Custom", (date(2025, 11, 1), date(2025, 11, 30))),
    "no_system": ([], "Full period", None),
}

pytestmark = pytest.mark.skipif(not (config.PROCESSED_DIR / "measurements_clean.parquet").exists(),
                                reason="processed data not available (run python -m src.pipeline)")


def _run(at):
    """AppTest re-sends single-select segmented controls as their raw string value, which it then iterates
    character by character; normalise them to one-element lists (what the browser sends) before each run."""
    for bg in at.button_group:
        v = bg.value
        if not isinstance(v, list):
            bg.set_value([] if v is None else [v])
    at.run()


@pytest.mark.parametrize("scenario", list(SCENARIOS))
@pytest.mark.parametrize("page", PAGES)
def test_page_runs(page, scenario):
    systems, preset, rng = SCENARIOS[scenario]
    at = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=180)
    at.run()
    at.switch_page(f"dashboard/views/{page}.py")
    _run(at)
    if page == "diagnostics":  # administration page: no filter bar
        assert not at.exception, [e.value for e in at.exception]
        return
    at.button_group(key="f_systems").set_value(systems)
    at.button_group(key="f_preset").set_value([preset])
    _run(at)
    if rng:
        at.date_input(key="f_range").set_value(rng)
        _run(at)
    assert not at.exception, [e.value for e in at.exception]
    f = at.session_state["filters"]
    assert tuple(f.systems) == tuple(s for s in ["A", "B", "300A"] if s in systems)
