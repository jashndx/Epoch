"""
database.py — Epoch Execution State Machine
SQLCipher-encrypted (AES-256) database layer for WIGs, Lead Measures, and Logs.
Falls back to plain sqlite3 when security is not initialized.
"""

import sqlite3 as _plain_sqlite3
from datetime import datetime
from config import DB_PATH, DB_BACKUP_PATH

# Try to import SQLCipher; fall back to plain sqlite3
try:
    import sqlcipher3 as _sqlcipher
    SQLCIPHER_AVAILABLE = True
except ImportError:
    _sqlcipher = None
    SQLCIPHER_AVAILABLE = False

# Module-level encryption key — set by execute.py after auth gate
_encryption_key = None


def set_encryption_key(key):
    """Set the module-level encryption key (called once at startup after auth)."""
    global _encryption_key
    _encryption_key = key


def get_db_connection():
    """
    Establish a connection to the database.
    If an encryption key is set and SQLCipher is available, opens an encrypted connection.
    Otherwise, opens a plain sqlite3 connection (for backward compatibility / pre-init-sec).
    """
    if _encryption_key and SQLCIPHER_AVAILABLE:
        conn = _sqlcipher.connect(DB_PATH)
        conn.row_factory = _sqlcipher.Row
        # Unlock the database with the AES-256 key (hex-encoded PRAGMA)
        conn.execute(f"PRAGMA key = \"x'{_encryption_key}'\";")
        conn.execute("PRAGMA foreign_keys = ON;")
    else:
        conn = _plain_sqlite3.connect(DB_PATH)
        conn.row_factory = _plain_sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Initialize the SQLite/SQLCipher database schema if tables do not exist."""
    with get_db_connection() as conn:
        # Create WIGs table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS wigs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                baseline_metric TEXT NOT NULL,
                target_metric TEXT NOT NULL,
                deadline TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('active', 'completed', 'archived'))
            );
        """)

        # Create Lead Measures table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS lead_measures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wig_id INTEGER NOT NULL,
                description TEXT NOT NULL,
                if_then_trigger TEXT NOT NULL,
                daily_binary_target INTEGER DEFAULT 1,
                FOREIGN KEY(wig_id) REFERENCES wigs(id) ON DELETE CASCADE
            );
        """)

        # Create Logs table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                date TEXT NOT NULL,
                lead_measure_id INTEGER NOT NULL,
                binary_success INTEGER NOT NULL CHECK(binary_success IN (0, 1)),
                PRIMARY KEY (date, lead_measure_id),
                FOREIGN KEY(lead_measure_id) REFERENCES lead_measures(id) ON DELETE CASCADE
            );
        """)
        conn.commit()


def seed_data():
    """Seed the database (currently disabled to keep environment clean)."""
    return False


def migrate_plaintext_to_encrypted(key):
    """
    Migrate an existing plain SQLite database to an AES-256 encrypted SQLCipher database.

    Strategy:
    1. Open the existing plain DB and dump all SQL.
    2. Rename it to .bak.
    3. Create a new encrypted DB and replay the SQL dump.
    """
    import os
    import shutil

    if not os.path.exists(DB_PATH):
        # No existing DB — nothing to migrate
        return False

    if not SQLCIPHER_AVAILABLE:
        raise RuntimeError("SQLCipher is required for encryption but sqlcipher3 is not installed.")

    # Step 1: Open the plain database and extract full SQL dump
    plain_conn = _plain_sqlite3.connect(DB_PATH)
    sql_dump = "\n".join(plain_conn.iterdump())
    plain_conn.close()

    # Step 2: Rename old DB to backup
    if os.path.exists(DB_BACKUP_PATH):
        os.remove(DB_BACKUP_PATH)
    shutil.move(DB_PATH, DB_BACKUP_PATH)

    # Step 3: Create a new encrypted database and replay the dump
    enc_conn = _sqlcipher.connect(DB_PATH)
    enc_conn.execute(f"PRAGMA key = \"x'{key}'\";")
    enc_conn.executescript(sql_dump)
    enc_conn.close()

    return True


def count_active_wigs(conn):
    """Count active WIGs."""
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM wigs WHERE status = 'active'")
    return cursor.fetchone()[0]


def add_wig(title, baseline_metric, target_metric, deadline, status='active'):
    """Add a WIG, enforcing the rule that at most 2 active WIGs are allowed."""
    with get_db_connection() as conn:
        if status == 'active' and count_active_wigs(conn) >= 2:
            raise ValueError("Focus constraint: A maximum of 2 active Wildly Important Goals (WIGs) are allowed to prevent system overload.")

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO wigs (title, baseline_metric, target_metric, deadline, status)
            VALUES (?, ?, ?, ?, ?)
        """, (title, baseline_metric, target_metric, deadline, status))
        conn.commit()
        return cursor.lastrowid


def update_wig_status(wig_id, status):
    """Update a WIG status, enforcing the active WIG limit."""
    with get_db_connection() as conn:
        if status == 'active':
            # Check if this WIG is already active, if not check the limit
            cursor = conn.cursor()
            cursor.execute("SELECT status FROM wigs WHERE id = ?", (wig_id,))
            row = cursor.fetchone()
            if row and row['status'] != 'active':
                if count_active_wigs(conn) >= 2:
                    raise ValueError("Focus constraint: A maximum of 2 active Wildly Important Goals (WIGs) are allowed to prevent system overload.")

        conn.execute("UPDATE wigs SET status = ? WHERE id = ?", (status, wig_id))
        conn.commit()


def add_lead_measure(wig_id, description, if_then_trigger, daily_binary_target=1):
    """Add a lead measure to an existing WIG."""
    with get_db_connection() as conn:
        # Check that WIG exists
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM wigs WHERE id = ?", (wig_id,))
        if not cursor.fetchone():
            raise ValueError(f"WIG ID {wig_id} does not exist.")

        cursor.execute("""
            INSERT INTO lead_measures (wig_id, description, if_then_trigger, daily_binary_target)
            VALUES (?, ?, ?, ?)
        """, (wig_id, description, if_then_trigger, daily_binary_target))
        conn.commit()
        return cursor.lastrowid


def get_active_wigs_with_measures():
    """Retrieve active WIGs and their associated lead measures."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM wigs WHERE status = 'active'")
        wigs = [dict(row) for row in cursor.fetchall()]

        for w in wigs:
            cursor.execute("SELECT * FROM lead_measures WHERE wig_id = ?", (w['id'],))
            w['lead_measures'] = [dict(row) for row in cursor.fetchall()]
        return wigs


def get_all_wigs_with_measures():
    """Retrieve all WIGs and their associated lead measures."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM wigs")
        wigs = [dict(row) for row in cursor.fetchall()]

        for w in wigs:
            cursor.execute("SELECT * FROM lead_measures WHERE wig_id = ?", (w['id'],))
            w['lead_measures'] = [dict(row) for row in cursor.fetchall()]
        return wigs


def log_lead_measure(date_str, lead_measure_id, binary_success):
    """Insert or replace execution log for a specific date and lead measure."""
    with get_db_connection() as conn:
        # Verify lead measure exists and is active
        cursor = conn.cursor()
        cursor.execute("""
            SELECT lm.id FROM lead_measures lm
            JOIN wigs w ON lm.wig_id = w.id
            WHERE lm.id = ? AND w.status = 'active'
        """, (lead_measure_id,))
        if not cursor.fetchone():
            raise ValueError(f"Active Lead Measure ID {lead_measure_id} not found.")

        conn.execute("""
            INSERT OR REPLACE INTO logs (date, lead_measure_id, binary_success)
            VALUES (?, ?, ?)
        """, (date_str, lead_measure_id, binary_success))
        conn.commit()


def get_log_for_date(date_str, lead_measure_id):
    """Retrieve log value for a specific date and lead measure, or None if not logged."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT binary_success FROM logs
            WHERE date = ? AND lead_measure_id = ?
        """, (date_str, lead_measure_id))
        row = cursor.fetchone()
        return row['binary_success'] if row else None


def get_lead_measure_history(lead_measure_id, dates_list):
    """Get the log results for a list of specific dates (maintaining order)."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        history = []
        for date_str in dates_list:
            cursor.execute("""
                SELECT binary_success FROM logs
                WHERE date = ? AND lead_measure_id = ?
            """, (date_str, lead_measure_id))
            row = cursor.fetchone()
            history.append(row['binary_success'] if row else None)
        return history
