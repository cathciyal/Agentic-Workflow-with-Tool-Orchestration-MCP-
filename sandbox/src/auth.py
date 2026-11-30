def is_locked(failed_attempts: int) -> bool:
    return failed_attempts > 3          # BUG: spec says lock at 3

def valid_password(password: str) -> bool:
    return len(password) >= 8

def same_user(a: str, b: str) -> bool:
    return a.lower() == b.lower()