"""Offline tests for database.py — CRUD, Goal Shielding, streak, commitments.

These exercise the plain sqlite3 fallback path (sqlcipher3 absent on CI).
"""

import pytest

import database


# ── WIG CRUD & Goal Shielding ─────────────────────────────────────────

def test_add_wig_returns_id(epoch):
    wid = database.add_wig("Ship engine", "no data", "sub-10ms", "30-09-2026")
    assert isinstance(wid, int) and wid > 0


def test_add_wig_rejects_empty_fields(epoch):
    with pytest.raises(ValueError):
        database.add_wig(" ", "b", "t", "30-09-2026")
    with pytest.raises(ValueError):
        database.add_wig("A", "", "t", "30-09-2026")
    with pytest.raises(ValueError):
        database.add_wig("A", "b", "", "30-09-2026")


def test_add_wig_rejects_bad_deadline(epoch):
    with pytest.raises(ValueError, match="DD-MM-YYYY"):
        database.add_wig("A", "b", "t", "not-a-date")


def test_goal_shielding_blocks_third_active(epoch):
    database.add_wig("A", "b", "t", "30-09-2026")
    database.add_wig("B", "b", "t", "30-09-2026")
    with pytest.raises(ValueError, match="maximum of 2"):
        database.add_wig("C", "b", "t", "30-09-2026")


def test_goal_shielding_allows_non_active(epoch):
    database.add_wig("A", "b", "t", "30-09-2026")
    database.add_wig("B", "b", "t", "30-09-2026")
    # archived/dropped don't count toward the limit
    database.add_wig("C", "b", "t", "30-09-2026", status="archived")
    database.add_wig("D", "b", "t", "30-09-2026", status="completed")


def test_update_wig_status_enforces_limit(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    w2 = database.add_wig("B", "b", "t", "30-09-2026")
    w3 = database.add_wig("C", "b", "t", "30-09-2026", status="dropped")
    # Re-activating the 3rd would exceed the cap
    with pytest.raises(ValueError, match="maximum of 2"):
        database.update_wig_status(w3, "active")
    # Free a slot, now allowed
    database.update_wig_status(w1, "completed")
    database.update_wig_status(w3, "active")


def test_update_wig_status_invalid_status(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    with pytest.raises(ValueError):
        database.update_wig_status(w1, "banana")


def test_update_wig_status_missing_id(epoch):
    with pytest.raises(ValueError, match="does not exist"):
        database.update_wig_status(999, "active")


def test_update_wig_edits_fields(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    database.update_wig(w1, title="New Title", target_metric="new target")
    wigs = database.get_wigs_by_status("all")
    got = next(w for w in wigs if w["id"] == w1)
    assert got["title"] == "New Title"
    assert got["target_metric"] == "new target"


def test_update_wig_edits_bad_deadline(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    with pytest.raises(ValueError):
        database.update_wig(w1, deadline="bad")


def test_delete_wig_cascades_leads(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    l1 = database.add_lead_measure(w1, "Opt", "If X then Y")
    database.log_lead_measure("2026-08-21", l1, 1)
    database.delete_wig(w1)
    wigs = database.get_wigs_by_status("all")
    assert all(w["id"] != w1 for w in wigs)


def test_get_wigs_by_status_filter(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    database.add_wig("B", "b", "t", "30-09-2026", status="completed")
    active = database.get_wigs_by_status("active")
    completed = database.get_wigs_by_status("completed")
    assert [w["id"] for w in active] == [w1]
    assert len(completed) == 1


# ── Lead Measures ─────────────────────────────────────────────────────

def test_add_lead_measure_types(wig_and_lead):
    wig_id, _ = wig_and_lead
    _bin = database.add_lead_measure(wig_id, "bin", "If A then B")
    _freq = database.add_lead_measure(wig_id, "freq", "If A then B",
                                      lead_type="frequency", target_frequency=4)
    _num = database.add_lead_measure(wig_id, "num", "If A then B",
                                     lead_type="numeric", target_value=10.0, unit="pages")
    leads = database.get_wigs_by_status("active")[0]["lead_measures"]
    by_id = {l["id"]: l for l in leads}
    assert by_id[_freq]["target_frequency"] == 4
    assert by_id[_num]["unit"] == "pages"
    assert by_id[_bin]["unit"] == "days"


def test_add_lead_measure_rejects_bad_frequency(wig_and_lead):
    wig_id, _ = wig_and_lead
    with pytest.raises(ValueError, match="between 1 and 7"):
        database.add_lead_measure(wig_id, "x", "If A then B",
                                  lead_type="frequency", target_frequency=9)


def test_add_lead_measure_rejects_non_positive_target(wig_and_lead):
    wig_id, _ = wig_and_lead
    with pytest.raises(ValueError, match="greater than 0"):
        database.add_lead_measure(wig_id, "x", "If A then B",
                                  lead_type="numeric", target_value=0)


def test_add_lead_measure_rejects_nonactive_wig(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    database.update_wig_status(w1, "completed")
    with pytest.raises(ValueError, match="must be active"):
        database.add_lead_measure(w1, "x", "If A then B")


def test_lead_measure_limit_per_wig(epoch):
    w1 = database.add_wig("A", "b", "t", "30-09-2026")
    for i in range(10):
        database.add_lead_measure(w1, f"lead {i}", "If A then B")
    with pytest.raises(ValueError, match="Maximum of 10"):
        database.add_lead_measure(w1, "one too many", "If A then B")


def test_update_lead_measure_fields(wig_and_lead):
    _, lead_id = wig_and_lead
    database.update_lead_measure(lead_id, description="new desc", lead_type="numeric",
                                 target_value=20.0, unit="hrs")
    leads = database.get_wigs_by_status("active")[0]["lead_measures"]
    got = next(l for l in leads if l["id"] == lead_id)
    assert got["description"] == "new desc"
    assert got["lead_type"] == "numeric"
    assert got["unit"] == "hrs"


def test_update_lead_measure_bad_frequency(wig_and_lead):
    _, lead_id = wig_and_lead
    with pytest.raises(ValueError):
        database.update_lead_measure(lead_id, target_frequency=0)


def test_delete_lead_measure(wig_and_lead):
    wig_id, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-21", lead_id, 1)
    database.delete_lead_measure(lead_id)
    wigs = database.get_wigs_by_status("all")
    got = next(w for w in wigs if w["id"] == wig_id)
    assert all(l["id"] != lead_id for l in got["lead_measures"])


# ── Logs ──────────────────────────────────────────────────────────────

def test_log_insert_and_read(wig_and_lead):
    _, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-21", lead_id, 1)
    row = database.get_log_for_date("2026-08-21", lead_id)
    assert row["binary_success"] == 1
    assert row["value"] == 1.0


def test_log_insert_or_replace(wig_and_lead):
    _, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-21", lead_id, 1)
    database.log_lead_measure("2026-08-21", lead_id, 0)  # overwrite
    row = database.get_log_for_date("2026-08-21", lead_id)
    assert row["binary_success"] == 0


def test_log_numeric_value_sets_binary(wig_and_lead):
    wig_id, _ = wig_and_lead
    nid = database.add_lead_measure(wig_id, "num", "If A then B",
                                    lead_type="numeric", target_value=10.0)
    database.log_lead_measure("2026-08-21", nid, 1, value=7.5)
    row = database.get_log_for_date("2026-08-21", nid)
    assert row["value"] == 7.5
    assert row["binary_success"] == 1


def test_log_rejects_inactive_lead(wig_and_lead):
    wig_id, lead_id = wig_and_lead
    database.update_wig_status(wig_id, "completed")
    with pytest.raises(ValueError, match="not found"):
        database.log_lead_measure("2026-08-21", lead_id, 1)


def test_log_history_preserves_order(wig_and_lead):
    _, lead_id = wig_and_lead
    dates = [f"2026-08-{d:02d}" for d in range(15, 22)]
    for idx, d in enumerate(dates):
        if idx % 2 == 0:
            database.log_lead_measure(d, lead_id, 1)
    history = database.get_lead_measure_history(lead_id, dates)
    assert len(history) == 7
    # even-index days logged, odd-index None
    assert history[0]["binary_success"] == 1
    assert history[1] is None
    assert history[6]["binary_success"] == 1


def test_delete_log(wig_and_lead):
    wig_id, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-21", lead_id, 1)
    database.delete_log("2026-08-21", lead_id)
    assert database.get_log_for_date("2026-08-21", lead_id) is None
    with pytest.raises(ValueError):
        database.delete_log("2026-08-21", lead_id)


# ── Streak ────────────────────────────────────────────────────────────

def test_streak_counts_consecutive_days(wig_and_lead):
    wig_id, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-19", lead_id, 1)
    database.log_lead_measure("2026-08-20", lead_id, 1)
    database.log_lead_measure("2026-08-21", lead_id, 1)
    assert database.calculate_streak("2026-08-21") == 3


def test_streak_broken_by_miss(wig_and_lead):
    wig_id, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-19", lead_id, 1)
    database.log_lead_measure("2026-08-20", lead_id, 0)  # miss
    database.log_lead_measure("2026-08-21", lead_id, 1)
    assert database.calculate_streak("2026-08-21") == 1


def test_streak_continues_from_pending_today(wig_and_lead):
    wig_id, lead_id = wig_and_lead
    database.log_lead_measure("2026-08-20", lead_id, 1)
    # Today (2026-08-21) isn't logged yet, but the streak looks back from today
    # and finds a success on the 20th -> streak of 1 is preserved.
    assert database.calculate_streak("2026-08-21") == 1


def test_streak_zero_no_active_leads(epoch):
    assert database.calculate_streak("2026-08-21") == 0


# ── Commitments ───────────────────────────────────────────────────────

def test_commitment_lifecycle(wig_and_lead):
    wig_id, _ = wig_and_lead
    cid = database.add_commitment("Write the design doc", wig_id)
    commits = database.get_commitments_by_status("pending")
    assert len(commits) == 1
    database.update_commitment_status(cid, "completed")
    done = database.get_commitments_by_status("completed")
    assert done[0]["id"] == cid
    assert done[0]["completed_at"] is not None
    assert not database.get_commitments_by_status("pending")
    database.delete_commitment(cid)
    assert not database.get_commitments_by_status("completed")


def test_commitment_rejects_missing_wig(epoch):
    with pytest.raises(ValueError):
        database.add_commitment("x", wig_id=999)


def test_commitment_filter_by_wig(wig_and_lead):
    wig_id, _ = wig_and_lead
    database.add_commitment("first", wig_id)
    database.add_commitment("second", None)  # general
    both = database.get_commitments_by_status("pending", wig_id=wig_id)
    assert len(both) == 1
    general = database.get_commitments_by_status("pending")
    assert len(general) == 2


def test_update_commitment_nullifies_completed_at(wig_and_lead):
    wig_id, _ = wig_and_lead
    cid = database.add_commitment("x", wig_id)
    database.update_commitment_status(cid, "completed")
    database.update_commitment_status(cid, "pending")
    row = database.get_commitments_by_status("all")[0]
    assert row["completed_at"] is None


# ── Migrations ────────────────────────────────────────────────────────

def test_migrate_schema_is_idempotent(epoch):
    # Fresh schema already has all columns; running again must not error.
    with database.get_db_connection() as conn:
        database.migrate_schema(conn)
        conn.commit()


def test_wig_progress_update(wig_and_lead):
    wig_id, _ = wig_and_lead
    database.update_wig_progress(wig_id, "45%")
    wigs = database.get_wigs_by_status("all")
    got = next(w for w in wigs if w["id"] == wig_id)
    assert got["current_metric"] == "45%"


def test_wig_progress_rejects_empty(wig_and_lead):
    wig_id, _ = wig_and_lead
    with pytest.raises(ValueError):
        database.update_wig_progress(wig_id, "  ")