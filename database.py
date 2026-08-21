"""
database.py — Epoch Execution State Machine
SQLCipher-encrypted (AES-256) database layer for WIGs, Lead Measures, and Logs.
Falls back to plain sqlite3 when security is not initialized.
"""

import sqlite3 as _plain_sqlite3
from datetime import datetime, timedelta
from config import DB_PATH, DB_BACKUP_PATH, MAX_ACTIVE_WIGS, MAX_LEADS_PER_WIG, VALID_WIG_STATUSES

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
        try:
            conn.execute("SELECT count(*) FROM sqlite_master;")
        except _sqlcipher.DatabaseError as e:
            conn.close()
            raise RuntimeError("Failed to decrypt database. Invalid key.") from e
        
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("PRAGMA foreign_keys = ON;")
    else:
        conn = _plain_sqlite3.connect(DB_PATH)
        conn.row_factory = _plain_sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def migrate_schema(conn):
    """Migrate database schema (e.g. adding missing columns)."""
    try:
        conn.execute("ALTER TABLE wigs ADD COLUMN created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))")
    except (_plain_sqlite3.OperationalError, Exception):
        pass # Column might already exist, or another error

    try:
        conn.execute("ALTER TABLE wigs ADD COLUMN current_metric TEXT")
    except (_plain_sqlite3.OperationalError, Exception):
        pass
        
    try:
        conn.execute("ALTER TABLE lead_measures ADD COLUMN created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))")
    except (_plain_sqlite3.OperationalError, Exception):
        pass

    try:
        conn.execute("ALTER TABLE lead_measures ADD COLUMN lead_type TEXT NOT NULL DEFAULT 'binary'")
    except (_plain_sqlite3.OperationalError, Exception):
        pass

    try:
        conn.execute("ALTER TABLE lead_measures ADD COLUMN target_frequency INTEGER DEFAULT 7")
    except (_plain_sqlite3.OperationalError, Exception):
        pass

    try:
        conn.execute("ALTER TABLE lead_measures ADD COLUMN target_value REAL DEFAULT 1.0")
    except (_plain_sqlite3.OperationalError, Exception):
        pass

    try:
        conn.execute("ALTER TABLE lead_measures ADD COLUMN unit TEXT")
    except (_plain_sqlite3.OperationalError, Exception):
        pass

    try:
        conn.execute("ALTER TABLE logs ADD COLUMN value REAL DEFAULT 1.0")
    except (_plain_sqlite3.OperationalError, Exception):
        pass

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS commitments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wig_id INTEGER,
                title TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending', 'completed', 'dropped')),
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                completed_at TEXT,
                FOREIGN KEY(wig_id) REFERENCES wigs(id) ON DELETE SET NULL
            );
        """)
    except (_plain_sqlite3.OperationalError, Exception):
        pass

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
                current_metric TEXT,
                deadline TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('active', 'completed', 'dropped', 'archived')),
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        """)

        # Create Lead Measures table (Flexible: binary, frequency, numeric)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS lead_measures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wig_id INTEGER NOT NULL,
                description TEXT NOT NULL,
                if_then_trigger TEXT NOT NULL,
                daily_binary_target INTEGER DEFAULT 1,
                lead_type TEXT NOT NULL DEFAULT 'binary' CHECK(lead_type IN ('binary', 'frequency', 'numeric')),
                target_frequency INTEGER DEFAULT 7,
                target_value REAL DEFAULT 1.0,
                unit TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                FOREIGN KEY(wig_id) REFERENCES wigs(id) ON DELETE CASCADE
            );
        """)

        # Create Logs table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                date TEXT NOT NULL,
                lead_measure_id INTEGER NOT NULL,
                binary_success INTEGER NOT NULL CHECK(binary_success IN (0, 1)),
                value REAL DEFAULT 1.0,
                PRIMARY KEY (date, lead_measure_id),
                FOREIGN KEY(lead_measure_id) REFERENCES lead_measures(id) ON DELETE CASCADE
            );
        """)

        # Create Commitments table (Discipline 4: Cadence of Accountability)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS commitments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wig_id INTEGER,
                title TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending', 'completed', 'dropped')),
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                completed_at TEXT,
                FOREIGN KEY(wig_id) REFERENCES wigs(id) ON DELETE SET NULL
            );
        """)
        migrate_schema(conn)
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
    """Add a WIG, enforcing the rule that at most MAX_ACTIVE_WIGS active WIGs are allowed."""
    if not title or not title.strip():
        raise ValueError("Title cannot be empty.")
    if not baseline_metric or not baseline_metric.strip():
        raise ValueError("Baseline metric cannot be empty.")
    if not target_metric or not target_metric.strip():
        raise ValueError("Target metric cannot be empty.")
    
    try:
        datetime.strptime(deadline, "%d-%m-%Y")
    except ValueError:
        raise ValueError("Deadline must be in DD-MM-YYYY format.")

    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if status == 'active' and count_active_wigs(conn) >= MAX_ACTIVE_WIGS:
            conn.rollback()
            raise ValueError(f"Focus constraint: A maximum of {MAX_ACTIVE_WIGS} active Wildly Important Goals (WIGs) are allowed to prevent system overload.")

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO wigs (title, baseline_metric, target_metric, deadline, status)
            VALUES (?, ?, ?, ?, ?)
        """, (title.strip(), baseline_metric.strip(), target_metric.strip(), deadline, status))
        conn.commit()
        return cursor.lastrowid


def update_wig_status(wig_id, status):
    """Update a WIG status, enforcing the active WIG limit."""
    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        
        cursor = conn.cursor()
        cursor.execute("SELECT status FROM wigs WHERE id = ?", (wig_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.rollback()
            raise ValueError(f"WIG ID {wig_id} does not exist.")
            
        if status == 'active' and row['status'] != 'active':
            if count_active_wigs(conn) >= MAX_ACTIVE_WIGS:
                conn.rollback()
                raise ValueError(f"Focus constraint: A maximum of {MAX_ACTIVE_WIGS} active Wildly Important Goals (WIGs) are allowed to prevent system overload.")

        cursor.execute("UPDATE wigs SET status = ? WHERE id = ?", (status, wig_id))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"WIG ID {wig_id} does not exist.")
        conn.commit()


def add_lead_measure(wig_id, description, if_then_trigger, daily_binary_target=1,
                     lead_type='binary', target_frequency=7, target_value=1.0, unit=None):
    """Add a flexible lead measure (binary, frequency, or numeric) to an active WIG."""
    if not description or not description.strip():
        raise ValueError("Lead measure description cannot be empty.")
    if not if_then_trigger or not if_then_trigger.strip():
        raise ValueError("Lead measure trigger cannot be empty.")

    description = description.strip()
    if_then_trigger = if_then_trigger.strip()

    if lead_type not in ('binary', 'frequency', 'numeric'):
        raise ValueError("Invalid lead_type. Must be 'binary', 'frequency', or 'numeric'.")

    if lead_type == 'frequency':
        target_frequency = int(target_frequency or 7)
        if not (1 <= target_frequency <= 7):
            raise ValueError("target_frequency must be between 1 and 7 days per week.")
        target_value = 1.0
        unit = "days"
    elif lead_type == 'numeric':
        target_value = float(target_value or 1.0)
        if target_value <= 0:
            raise ValueError("target_value must be greater than 0.")
        unit = unit.strip() if unit and unit.strip() else "units"
        target_frequency = 7
    else:  # binary
        target_frequency = 7
        target_value = 1.0
        unit = "days"

    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        cursor.execute("SELECT status FROM wigs WHERE id = ?", (wig_id,))
        row = cursor.fetchone()
        if not row:
            conn.rollback()
            raise ValueError(f"WIG ID {wig_id} does not exist.")
        
        if row['status'] != 'active':
            conn.rollback()
            raise ValueError(f"Cannot add lead measure: WIG ID {wig_id} is {row['status']}, must be active.")
            
        cursor.execute("SELECT COUNT(*) FROM lead_measures WHERE wig_id = ?", (wig_id,))
        lead_count = cursor.fetchone()[0]
        if lead_count >= MAX_LEADS_PER_WIG:
            conn.rollback()
            raise ValueError(f"Maximum of {MAX_LEADS_PER_WIG} lead measures allowed per WIG.")

        cursor.execute("""
            INSERT INTO lead_measures (wig_id, description, if_then_trigger, daily_binary_target, lead_type, target_frequency, target_value, unit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (wig_id, description, if_then_trigger, daily_binary_target, lead_type, target_frequency, target_value, unit))
        conn.commit()
        return cursor.lastrowid


def update_wig(wig_id, **kwargs):
    """Update a WIG's fields."""
    updates = []
    params = []
    
    if 'title' in kwargs:
        if not kwargs['title'] or not kwargs['title'].strip():
            raise ValueError("Title cannot be empty.")
        updates.append("title = ?")
        params.append(kwargs['title'].strip())
        
    if 'baseline_metric' in kwargs:
        if not kwargs['baseline_metric'] or not kwargs['baseline_metric'].strip():
            raise ValueError("Baseline metric cannot be empty.")
        updates.append("baseline_metric = ?")
        params.append(kwargs['baseline_metric'].strip())
        
    if 'target_metric' in kwargs:
        if not kwargs['target_metric'] or not kwargs['target_metric'].strip():
            raise ValueError("Target metric cannot be empty.")
        updates.append("target_metric = ?")
        params.append(kwargs['target_metric'].strip())
        
    if 'deadline' in kwargs:
        try:
            datetime.strptime(kwargs['deadline'], "%d-%m-%Y")
        except ValueError:
            raise ValueError("Deadline must be in DD-MM-YYYY format.")
        updates.append("deadline = ?")
        params.append(kwargs['deadline'])

    if not updates:
        return True

    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        
        query = f"UPDATE wigs SET {', '.join(updates)} WHERE id = ?"
        params.append(wig_id)
        
        cursor.execute(query, tuple(params))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"WIG ID {wig_id} does not exist.")
            
        conn.commit()
        return True


def delete_wig(wig_id):
    """Delete a WIG by ID. CASCADE handles leads and logs."""
    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        cursor.execute("DELETE FROM wigs WHERE id = ?", (wig_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"WIG ID {wig_id} does not exist.")
        conn.commit()


def update_lead_measure(lead_id, **kwargs):
    """Update lead measure fields."""
    updates = []
    params = []
    
    if 'description' in kwargs:
        if not kwargs['description'] or not kwargs['description'].strip():
            raise ValueError("Description cannot be empty.")
        updates.append("description = ?")
        params.append(kwargs['description'].strip())
    if 'if_then_trigger' in kwargs:
        if not kwargs['if_then_trigger'] or not kwargs['if_then_trigger'].strip():
            raise ValueError("Trigger cannot be empty.")
        updates.append("if_then_trigger = ?")
        params.append(kwargs['if_then_trigger'].strip())
    if 'lead_type' in kwargs:
        if kwargs['lead_type'] not in ('binary', 'frequency', 'numeric'):
            raise ValueError("Invalid lead_type. Must be binary, frequency, or numeric.")
        updates.append("lead_type = ?")
        params.append(kwargs['lead_type'])
    if 'target_frequency' in kwargs:
        freq = int(kwargs['target_frequency'])
        if not (1 <= freq <= 7):
            raise ValueError("target_frequency must be between 1 and 7.")
        updates.append("target_frequency = ?")
        params.append(freq)
    if 'target_value' in kwargs:
        val = float(kwargs['target_value'])
        if val <= 0:
            raise ValueError("target_value must be > 0.")
        updates.append("target_value = ?")
        params.append(val)
    if 'unit' in kwargs:
        if kwargs['unit'] is not None:
            updates.append("unit = ?")
            params.append(kwargs['unit'].strip() or "units")
        
    if not updates:
        return True

    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        
        query = f"UPDATE lead_measures SET {', '.join(updates)} WHERE id = ?"
        params.append(lead_id)
        
        cursor.execute(query, tuple(params))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"Lead measure ID {lead_id} does not exist.")
            
        conn.commit()
        return True


def delete_lead_measure(lead_id):
    """Delete a lead measure by ID. CASCADE handles logs."""
    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        cursor.execute("DELETE FROM lead_measures WHERE id = ?", (lead_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"Lead measure ID {lead_id} does not exist.")
        conn.commit()


def delete_log(date_str, lead_measure_id):
    """Delete a specific log entry."""
    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        cursor.execute("DELETE FROM logs WHERE date = ? AND lead_measure_id = ?", (date_str, lead_measure_id))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"Log for date {date_str} and lead ID {lead_measure_id} does not exist.")
        conn.commit()


def get_wigs_by_status(status_filter=None):
    """Retrieve WIGs optionally filtered by status, and their associated lead measures."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if status_filter and status_filter != 'all':
            cursor.execute("SELECT * FROM wigs WHERE status = ?", (status_filter,))
        else:
            cursor.execute("SELECT * FROM wigs")
            
        wigs = [dict(row) for row in cursor.fetchall()]

        for w in wigs:
            cursor.execute("SELECT * FROM lead_measures WHERE wig_id = ?", (w['id'],))
            w['lead_measures'] = [dict(row) for row in cursor.fetchall()]
        return wigs


def get_leads_for_active_wigs():
    """Returns leads only for WIGs with status='active'."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT lm.* FROM lead_measures lm
            JOIN wigs w ON lm.wig_id = w.id
            WHERE w.status = 'active'
        """)
        return [dict(row) for row in cursor.fetchall()]


def get_active_wigs_with_measures():
    """Retrieve active WIGs and their associated lead measures."""
    return get_wigs_by_status('active')


def get_all_wigs_with_measures():
    """Retrieve all WIGs and their associated lead measures."""
    return get_wigs_by_status('all')


def log_lead_measure(date_str, lead_measure_id, binary_success, value=None):
    """Insert or replace execution log for a specific date and lead measure."""
    if value is None:
        value = float(binary_success)
    else:
        value = float(value)
        binary_success = 1 if value > 0 else 0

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
            INSERT OR REPLACE INTO logs (date, lead_measure_id, binary_success, value)
            VALUES (?, ?, ?, ?)
        """, (date_str, lead_measure_id, binary_success, value))
        conn.commit()


def get_log_for_date(date_str, lead_measure_id):
    """Retrieve log value for a specific date and lead measure, or None if not logged."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT binary_success, value FROM logs
            WHERE date = ? AND lead_measure_id = ?
        """, (date_str, lead_measure_id))
        row = cursor.fetchone()
        if not row:
            return None
        return dict(row)


def get_lead_measure_history(lead_measure_id, dates_list):
    """Get the log results for a list of specific dates (maintaining order)."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        history = []
        for date_str in dates_list:
            cursor.execute("""
                SELECT binary_success, value FROM logs
                WHERE date = ? AND lead_measure_id = ?
            """, (date_str, lead_measure_id))
            row = cursor.fetchone()
            history.append(dict(row) if row else None)
        return history


# ──────────────────────────────────────────────────────────────────────
# Commitments (Discipline 4: Cadence of Accountability)
# ──────────────────────────────────────────────────────────────────────

def add_commitment(title, wig_id=None):
    """Add a weekly high-leverage commitment."""
    if not title or not title.strip():
        raise ValueError("Commitment title cannot be empty.")

    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        if wig_id is not None:
            cursor.execute("SELECT id FROM wigs WHERE id = ?", (wig_id,))
            if not cursor.fetchone():
                conn.rollback()
                raise ValueError(f"WIG ID {wig_id} does not exist.")

        cursor.execute("""
            INSERT INTO commitments (wig_id, title, status)
            VALUES (?, ?, 'pending')
        """, (wig_id, title.strip()))
        conn.commit()
        return cursor.lastrowid


def get_commitments_by_status(status_filter='pending', wig_id=None):
    """Retrieve commitments optionally filtered by status and wig_id."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = """
            SELECT c.*, w.title as wig_title 
            FROM commitments c
            LEFT JOIN wigs w ON c.wig_id = w.id
        """
        clauses = []
        params = []

        if status_filter and status_filter != 'all':
            clauses.append("c.status = ?")
            params.append(status_filter)

        if wig_id is not None:
            clauses.append("c.wig_id = ?")
            params.append(wig_id)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        query += " ORDER BY c.id DESC"
        cursor.execute(query, tuple(params))
        return [dict(row) for row in cursor.fetchall()]


def get_all_commitments():
    """Retrieve all commitments."""
    return get_commitments_by_status('all')


def update_commitment_status(commitment_id, status):
    """Update a commitment's status (pending, completed, dropped)."""
    valid_statuses = {'pending', 'completed', 'dropped'}
    if status not in valid_statuses:
        raise ValueError(f"Invalid status '{status}'. Must be one of: {', '.join(valid_statuses)}")

    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        completed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status == 'completed' else None

        cursor.execute("""
            UPDATE commitments 
            SET status = ?, completed_at = ?
            WHERE id = ?
        """, (status, completed_at, commitment_id))

        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"Commitment ID {commitment_id} does not exist.")

        conn.commit()
        return True


def delete_commitment(commitment_id):
    """Delete a commitment by ID."""
    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        cursor.execute("DELETE FROM commitments WHERE id = ?", (commitment_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"Commitment ID {commitment_id} does not exist.")
        conn.commit()
        return True


# ──────────────────────────────────────────────────────────────────────
# Lag Progress & Streaks (Discipline 1 & 3: Scoreboard & Focus)
# ──────────────────────────────────────────────────────────────────────

def update_wig_progress(wig_id, current_metric):
    """Update a WIG's current lag progress metric."""
    if not current_metric or not current_metric.strip():
        raise ValueError("Current metric cannot be empty.")

    with get_db_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        cursor = conn.cursor()
        cursor.execute("UPDATE wigs SET current_metric = ? WHERE id = ?", (current_metric.strip(), wig_id))
        if cursor.rowcount == 0:
            conn.rollback()
            raise ValueError(f"WIG ID {wig_id} does not exist.")
        conn.commit()
        return True


def calculate_streak(today_date_str):
    """Calculate current consecutive execution streak (in days)."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Get active lead measure IDs
        cursor.execute("""
            SELECT lm.id FROM lead_measures lm
            JOIN wigs w ON lm.wig_id = w.id
            WHERE w.status = 'active'
        """)
        active_ids = [row[0] for row in cursor.fetchall()]
        if not active_ids:
            return 0

        placeholders = ",".join("?" for _ in active_ids)
        today = datetime.strptime(today_date_str, "%Y-%m-%d").date()
        
        # Check today's success
        cursor.execute(f"""
            SELECT COUNT(*) FROM logs 
            WHERE date = ? AND lead_measure_id IN ({placeholders}) AND binary_success = 1
        """, (today_date_str, *active_ids))
        today_success = cursor.fetchone()[0] > 0

        streak = 0
        if today_success:
            streak += 1
            current_check_date = today - timedelta(days=1)
        else:
            current_check_date = today - timedelta(days=1)

        # Loop backwards
        for _ in range(365):
            d_str = current_check_date.strftime("%Y-%m-%d")
            cursor.execute(f"""
                SELECT COUNT(*) FROM logs 
                WHERE date = ? AND lead_measure_id IN ({placeholders}) AND binary_success = 1
            """, (d_str, *active_ids))
            day_success = cursor.fetchone()[0] > 0
            if day_success:
                streak += 1
                current_check_date -= timedelta(days=1)
            else:
                break

        return streak


