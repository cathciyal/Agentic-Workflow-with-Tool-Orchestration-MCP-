from src.auth import is_locked, valid_password, same_user

def test_lockout():
    assert is_locked(3) is True

def test_password():
    assert valid_password("abcdefgh") is True
    assert valid_password("abc") is False

def test_username_case():
    assert same_user("Alice", "alice") is True