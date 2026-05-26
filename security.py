"""
security.py — Aegis Protocol
Handles cryptographic key generation, OS keychain storage/retrieval,
and the access-denied failsafe for the Epoch Execution Engine.
"""

import sys
import secrets

try:
    import keyring
except ImportError:
    keyring = None

from config import KEYRING_SERVICE_NAME, KEYRING_KEY_NAME, AEGIS_MARKER_PATH
import os


def generate_key():
    """Generate a 256-bit (32-byte) cryptographic key as a 64-char hex string."""
    return secrets.token_hex(32)


def store_key(key):
    """Store the encryption key in the OS native keychain."""
    if keyring is None:
        print("Error: 'keyring' library is not installed. Run: pip install keyring")
        sys.exit(1)
    keyring.set_password(KEYRING_SERVICE_NAME, KEYRING_KEY_NAME, key)


def retrieve_key():
    """
    Silently retrieve the encryption key from the OS keychain.
    Returns the key string, or None if not found / access denied.
    """
    if keyring is None:
        return None
    try:
        return keyring.get_password(KEYRING_SERVICE_NAME, KEYRING_KEY_NAME)
    except Exception:
        return None


def is_security_initialized():
    """Check whether the Aegis encryption layer has been activated."""
    return os.path.exists(AEGIS_MARKER_PATH)


def write_aegis_marker():
    """Write the .aegis marker file to signal that encryption is active."""
    with open(AEGIS_MARKER_PATH, "w", encoding="utf-8") as f:
        f.write("AEGIS_ACTIVE\n")


def access_denied():
    """Print a red Access Denied message and terminate immediately."""
    # ANSI escape for bold red text — works on Windows 10+ terminals, PowerShell, and all *nix
    RED = "\033[1;91m"
    RESET = "\033[0m"
    print(f"{RED}Access Denied: Unrecognized User{RESET}", file=sys.stderr)
    sys.exit(1)
