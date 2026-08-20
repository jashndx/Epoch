import os
from pathlib import Path

VERSION = "0.3.0"

# Create a hidden .epoch directory in the user's home folder for state storage
HOME_DIR = Path.home()
EPOCH_DIR = os.environ.get('EPOCH_DIR', os.path.join(HOME_DIR, ".epoch"))

# Ensure the directory exists
os.makedirs(EPOCH_DIR, exist_ok=True)

# Point all state files to the user's home directory
DB_PATH = os.path.join(EPOCH_DIR, "execution_state.db")
DB_BACKUP_PATH = os.path.join(EPOCH_DIR, "execution_state.db.bak")
LEDGER_PATH = os.path.join(EPOCH_DIR, "accountability_ledger.md")
AEGIS_MARKER_PATH = os.path.join(EPOCH_DIR, ".aegis")

VALID_WIG_STATUSES = {'active', 'completed', 'dropped', 'archived'}
MAX_ACTIVE_WIGS = 2
MAX_LEADS_PER_WIG = 10

# Monochromatic terminal styles
ASCII_BLOCK_SUCCESS = "\u2588"
ASCII_BLOCK_FAILURE = "\u2591"
ASCII_BLOCK_EMPTY = "."

# Goal Shielding weekday config (Mon-Sat = 0-5)
SHIELDED_WEEKDAYS = {0, 1, 2, 3, 4, 5}

# OS keychain identifiers
KEYRING_SERVICE_NAME = "epoch_execution_engine"
KEYRING_KEY_NAME = "db_encryption_key"
