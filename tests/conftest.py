# conftest.py — Epoch offline test bootstrap
#
# Runs entirely offline: keyring and sqlcipher3 are NOT installed on CI hosts,
# so the plain sqlite3 fallback path is exercised (the exact path used before
# `epoch init-sec`). Every test uses an isolated temporary ~/.epoch directory.

import os
import tempfile

# Must be set BEFORE any module (config.py) computes DB_PATH from EPOCH_DIR.
# EPOCH_DIR is read at config import time, so set it here at conftest load,
# before pytest imports the test modules (and thus config).
_TESTDIR = tempfile.mkdtemp(prefix="epoch_test_")
os.environ["EPOCH_DIR"] = _TESTDIR


import pytest  # noqa: E402

import config  # noqa: E402
import database  # noqa: E402
import execute  # noqa: E402
import security  # noqa: E402


@pytest.fixture
def epoch(monkeypatch, tmp_path):
    """Isolate all Epoch state paths to a fresh tmp_path and init the schema."""
    db = str(tmp_path / "execution_state.db")
    db_bak = str(tmp_path / "execution_state.db.bak")
    ledger = str(tmp_path / "accountability_ledger.md")
    marker = str(tmp_path / ".aegis")

    monkeypatch.setattr(config, "DB_PATH", db)
    monkeypatch.setattr(config, "DB_BACKUP_PATH", db_bak)
    monkeypatch.setattr(config, "LEDGER_PATH", ledger)
    monkeypatch.setattr(config, "AEGIS_MARKER_PATH", marker)

    monkeypatch.setattr(database, "DB_PATH", db)
    monkeypatch.setattr(database, "DB_BACKUP_PATH", db_bak)

    monkeypatch.setattr(execute, "DB_PATH", db)
    monkeypatch.setattr(execute, "LEDGER_PATH", ledger)

    monkeypatch.setattr(security, "AEGIS_MARKER_PATH", marker)

    database.init_db()
    return tmp_path


@pytest.fixture
def wig_and_lead(epoch):
    """A WIG plus one binary lead measure, returning their ids."""
    wig_id = database.add_wig("Ship engine", "no data", "sub-10ms", "30-09-2026")
    lead_id = database.add_lead_measure(
        wig_id, "Algorithm Opt", "If I finish standup, then I code 45m"
    )
    return wig_id, lead_id