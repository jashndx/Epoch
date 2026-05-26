import os

# Base directory where the CLI tool script resides
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Database path (stored in the tool's base directory for persistence)
DB_PATH = os.path.join(BASE_DIR, "execution_state.db")

# Backup path for the old unencrypted database (created during migration)
DB_BACKUP_PATH = os.path.join(BASE_DIR, "execution_state.db.bak")

# Accountability ledger path
LEDGER_PATH = os.path.join(BASE_DIR, "accountability_ledger.md")

# Monochromatic terminal styles
ASCII_BLOCK_SUCCESS = "\u2588"
ASCII_BLOCK_FAILURE = "\u2591"
ASCII_BLOCK_EMPTY = "."

# Goal Shielding weekday config (hides lagging indicators on weekdays: Mon-Fri = 0-4, or Mon-Sat = 0-5)
# We will treat Mon-Sat as the "week" where shielding is active, showing outcome metrics only on Sunday or via manual override.
SHIELDED_WEEKDAYS = {0, 1, 2, 3, 4, 5}  # Monday (0) to Saturday (5)

# ──────────────────────────────────────────────────────────────────────
# Aegis Protocol: Security & Keychain Configuration
# ──────────────────────────────────────────────────────────────────────

# OS keychain identifiers (Windows Credential Vault / macOS Keychain / Linux Secret Service)
KEYRING_SERVICE_NAME = "epoch_execution_engine"
KEYRING_KEY_NAME = "db_encryption_key"

# Marker file that signals "this installation is encrypted"
AEGIS_MARKER_PATH = os.path.join(BASE_DIR, ".aegis")
