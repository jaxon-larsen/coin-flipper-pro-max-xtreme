import hashlib
import re
import secrets
import unicodedata

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerifyMismatchError
except ImportError:  # pragma: no cover - exercised only when argon2-cffi is missing
    PasswordHasher = None
    VerifyMismatchError = Exception

_PASSWORD_HASHER = PasswordHasher() if PasswordHasher is not None else None
_MIN_INPUT_LEN = 8

_PASSWORD_RULES: list[tuple[str, re.Pattern[str] | None, str]] = [
    ("min_length", None, f"Password must be at least {_MIN_INPUT_LEN} characters long"),
    ("uppercase", re.compile(r"[A-Z]"), "Password must contain at least one uppercase letter"),
    ("lowercase", re.compile(r"[a-z]"), "Password must contain at least one lowercase letter"),
    ("digit", re.compile(r"\d"), "Password must contain at least one number"),
    (
        "symbol",
        re.compile(r"""[ !"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~]"""),
        "Password must contain at least one symbol",
    ),
]


def clean_input(dirtyinput: str) -> str:
    normalized = unicodedata.normalize("NFKC", dirtyinput or "")
    return "".join(char for char in normalized if char.isprintable())


def _scrypt_hash(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    derived_key = hashlib.scrypt(
        clean_input(password).encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt.hex()}${derived_key.hex()}", salt.hex()


def password_hash(password: str) -> tuple[str, str]:
    cleaned_password = clean_input(password)
    if _PASSWORD_HASHER is not None:
        hashed = _PASSWORD_HASHER.hash(cleaned_password)
        return hashed, ""

    hashed, salt = _scrypt_hash(cleaned_password)
    return hashed, salt


def verify_password(password: str, hashed_password: str) -> bool:
    cleaned_password = clean_input(password)

    if hashed_password.startswith("scrypt$"):
        _, salt_hex, expected_hash = hashed_password.split("$", 2)
        recalculated_hash, _ = _scrypt_hash(cleaned_password, salt_hex)
        return secrets.compare_digest(recalculated_hash.split("$", 2)[2], expected_hash)

    if _PASSWORD_HASHER is None:
        return False

    try:
        return _PASSWORD_HASHER.verify(hashed_password, cleaned_password)
    except VerifyMismatchError:
        return False
def validate(password: str):
    cleaned_password = clean_input(password)
    error_messages: list[str] = []

    if len(cleaned_password) < _MIN_INPUT_LEN:
        error_messages.append(_PASSWORD_RULES[0][2])

    for _, pattern, message in _PASSWORD_RULES[1:]:
        if pattern is not None and not pattern.search(cleaned_password):
            error_messages.append(message)

    return len(error_messages) == 0, error_messages
