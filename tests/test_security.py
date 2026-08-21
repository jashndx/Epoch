"""Offline tests for security.py — key generation, validation, keychain (mocked).

keyring is not installed on CI hosts, so we inject a fake keyring backed by a
dict to exercise store/retrieve without touching the OS credential vault.
"""

import pytest

import security


class FakeKeyring:
    """Minimal dict-backed stand-in for the `keyring` library."""

    def __init__(self):
        self._store = {}

    def set_password(self, service, user, password):
        self._store[(service, user)] = password

    def get_password(self, service, user):
        return self._store.get((service, user))


@pytest.fixture
def fake_keyring(monkeypatch):
    kr = FakeKeyring()
    monkeypatch.setattr(security, "keyring", kr)
    return kr


def test_generate_key_length_and_hex():
    for _ in range(20):
        key = security.generate_key()
        assert len(key) == 64
        # all hex
        int(key, 16)


def test_validate_key_format_accepts_valid():
    key = "a" * 64
    assert security.validate_key_format(key) is True


def test_validate_key_format_rejects_bad():
    with pytest.raises(ValueError):
        security.validate_key_format("z" * 64)  # not hex
    with pytest.raises(ValueError):
        security.validate_key_format("ab" * 30)  # wrong length (60)


def test_import_key_stores_and_marks(monkeypatch, fake_keyring, tmp_path):
    marker = str(tmp_path / ".aegis")
    monkeypatch.setattr(security, "AEGIS_MARKER_PATH", marker)
    key = "f" * 64
    assert security.import_key(key) is True
    assert fake_keyring._store[(security.KEYRING_SERVICE_NAME, security.KEYRING_KEY_NAME)] == key
    assert security.is_security_initialized() is True


def test_import_key_rejects_invalid(monkeypatch, fake_keyring, tmp_path):
    marker = str(tmp_path / ".aegis")
    monkeypatch.setattr(security, "AEGIS_MARKER_PATH", marker)
    with pytest.raises(ValueError):
        security.import_key("short")
    assert not fake_keyring._store  # nothing stored on failure


def test_store_and_retrieve_roundtrip(fake_keyring):
    key = "abc123" * 8
    security.store_key(key)
    assert security.retrieve_key() == key


def test_retrieve_returns_none_when_missing(fake_keyring):
    assert security.retrieve_key() is None


def test_retrieve_returns_none_when_keyring_absent(monkeypatch):
    monkeypatch.setattr(security, "keyring", None)
    assert security.retrieve_key() is None


def test_security_init_marker_roundtrip(monkeypatch, tmp_path):
    marker = str(tmp_path / ".aegis")
    monkeypatch.setattr(security, "AEGIS_MARKER_PATH", marker)
    assert security.is_security_initialized() is False
    security.write_aegis_marker()
    assert security.is_security_initialized() is True


def test_access_denied_exits(monkeypatch, capsys):
    import io
    err = io.StringIO()
    monkeypatch.setattr("sys.stderr", err)
    with pytest.raises(SystemExit) as exc:
        security.access_denied()
    assert exc.value.code == 1
    out = err.getvalue()
    assert "Access Denied" in out