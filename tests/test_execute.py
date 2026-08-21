"""Offline tests for execute.py — CLI helpers, board math, share report.

These avoid interactive input() paths and instead unit-test the pure helpers
that drive the CLI: bar rendering, win-rate math, pace engine, date parsing.
"""

import json

import pytest

import execute
from execute import (
    _calculate_lead_progress,
    _calculate_wig_pace,
    _extract_numeric,
    _parse_user_date,
    _to_display_date,
    _build_summary,
    _compute_board_stats,
)

import database


# ── Date / numeric helpers ────────────────────────────────────────────

def test_extract_numeric():
    assert _extract_numeric("21%") == 21.0
    assert _extract_numeric("3.5 GPA") == 3.5
    assert _extract_numeric("100") == 100.0
    assert _extract_numeric("-2.5") == -2.5
    assert _extract_numeric("") is None
    assert _extract_numeric(None) is None
    assert _extract_numeric("no numbers here") is None


def test_parse_and_display_date_roundtrip():
    iso, dt = _parse_user_date("21-08-2026")
    assert iso == "2026-08-21"
    assert _to_display_date(iso) == "21-08-2026"


def test_to_display_date_passthrough_on_error():
    assert _to_display_date("not a date") == "not a date"


# ── Lead progress: bar + rate + today tag ─────────────────────────────

def _lead(**over):
    base = {"lead_type": "binary", "target_frequency": 7, "target_value": 1.0,
            "unit": "days", "created_at": "2026-08-15 09:00:00"}
    base.update(over)
    return base


def _history(days, confronted=True):
    """Build a 7-entry history where the rightmost `days` entries are logged wins."""
    out = [None] * (7 - days)
    out += [{"binary_success": 1, "value": 1.0}] * days
    return out


def test_binary_progress_full_window(wig_and_lead):
    lm = _lead()
    h = _history(7)
    prog = _calculate_lead_progress(lm, h, "2026-08-21")
    assert prog["rate"] == 100.0
    assert prog["bar"] == "\u2588" * 7
    assert prog["today_tag"] == "DONE"
    assert prog["stat_label"] == "7/7 days"


def test_binary_progress_half_window():
    lm = _lead()
    h = [None, None, None, {"binary_success": 1, "value": 1.0}] + \
        [None] * 3
    # 1 success in a 7-day window = 1/7 lane... but bar should reflect full width
    prog = _calculate_lead_progress(lm, h, "2026-08-21")
    assert prog["rate"] == pytest.approx(14.2857, abs=0.01)
    assert prog["stat_label"] == "1/7 days"


def test_binary_bar_width_matches_window():
    """Regression: a lead created today must not render 6 phantom failure bars."""
    lm = _lead(created_at="2026-08-21 09:00:00")  # window_days == 1
    h = _history(1)
    prog = _calculate_lead_progress(lm, h, "2026-08-21")
    assert prog["stat_label"] == "1/1 days"
    assert len(prog["bar"]) == 1
    assert prog["bar"] == "\u2588"


def test_frequency_progress_capped_by_target():
    lm = _lead(lead_type="frequency", target_frequency=3)
    h = _history(7)
    prog = _calculate_lead_progress(lm, h, "2026-08-21")
    # 7 successes, target 3 -> effective target is 3 -> rate capped at 100
    assert prog["rate"] == 100.0
    assert prog["stat_label"] == "7/3 target days"


def test_numeric_progress():
    lm = _lead(lead_type="numeric", target_value=10.0, unit="pages")
    h = [{"binary_success": 1, "value": 3.0}] * 7
    prog = _calculate_lead_progress(lm, h, "2026-08-21")
    # total 21 pages, weekly target 10 -> capped at 100
    assert prog["rate"] == 100.0
    assert prog["stat_label"] == "21.0/10.0 pages"
    assert prog["today_tag"] == "+3.0 pages"


def test_numeric_progress_zero_values_are_failures():
    lm = _lead(lead_type="numeric", target_value=5.0, unit="hrs")
    h = [{"binary_success": 1, "value": 2.0}, None, None, None, None, None,
         {"binary_success": 0, "value": 0.0}]
    prog = _calculate_lead_progress(lm, h, "2026-08-21")
    assert prog["today_tag"] == "+0.0 hrs"
    assert prog["stat_label"] == "2.0/5.0 hrs"


# ── WIG pace engine ───────────────────────────────────────────────────

def _wig(**over):
    base = {"id": 1, "title": "W", "baseline_metric": "0", "target_metric": "100",
            "current_metric": None, "deadline": "22-09-2026", "status": "active",
            "created_at": "2026-08-15 00:00:00"}
    base.update(over)
    return base


class _FakeToday:
    def __init__(self, iso):
        from datetime import datetime
        self._dt = datetime.strptime(iso, "%Y-%m-%d")

    def date(self):
        return self._dt.date()


def test_pace_on_track():
    w = _wig(baseline_metric="no data", target_metric="live pipeline")
    info = _calculate_wig_pace(w, _FakeToday("2026-08-21"))
    assert info["progress_pct"] is None  # non-numeric -> no %
    assert info["pace_tag"] == "IN PROGRESS"


def test_pace_ahead_when_current_past_target():
    w = _wig(current_metric="80")
    info = _calculate_wig_pace(w, _FakeToday("2026-08-21"))
    assert info["progress_pct"] == 80.0
    assert info["pace_tag"] == "AHEAD OF PACE"


def test_pace_past_deadline():
    w = _wig(deadline="10-08-2026")
    info = _calculate_wig_pace(w, _FakeToday("2026-08-21"))
    assert info["pace_tag"] == "PAST DEADLINE"


def test_pace_goal_achieved():
    w = _wig(current_metric="100")
    info = _calculate_wig_pace(w, _FakeToday("2026-08-21"))
    assert info["pace_tag"] == "GOAL ACHIEVED"


def test_pace_bad_deadline_graceful():
    w = _wig(deadline="garbage")
    info = _calculate_wig_pace(w, _FakeToday("2026-08-21"))
    assert info["pace_tag"] == "IN PROGRESS"
    assert info["days_left"] == 0


# ── Board summary & aggregate ─────────────────────────────────────────

def test_build_summary_empty(epoch):
    s = _build_summary()
    assert s is None or s["win_rate"] == 0.0


def test_build_summary_with_data(wig_and_lead):
    wig_id, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-21", lead_id, 1)
    s = _build_summary()
    assert s is not None
    assert s["win_rate"] == 100.0
    assert s["streak"] == 1
    assert s["active_wigs"] == 1
    assert s["completed_today"] == 1
    assert s["pending_today"] == 0


def test_compute_board_stats_empty(epoch):
    with pytest.raises(ValueError):
        _compute_board_stats([], "2026-08-21")


# ── Share report text ─────────────────────────────────────────────────

def test_share_raw_builds_markdown(wig_and_lead):
    import io
    from contextlib import redirect_stdout
    wig_id, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-21", lead_id, 1)
    buf = io.StringIO()
    with redirect_stdout(buf):
        execute.cmd_share(_FakeArgs(raw=True, no_retro=True, mentor="Prof. Miller"))
    out = buf.getvalue()
    assert "# WEEKLY EXECUTION REPORT" in out
    assert "Prof. Miller" in out
    assert "Wildly Important Goals" in out


class _FakeArgs:
    def __init__(self, **kw):
        self.__dict__.update({"mentor": None, "raw": False, "no_retro": False})
        self.__dict__.update(kw)

    def __getattr__(self, item):
        return None