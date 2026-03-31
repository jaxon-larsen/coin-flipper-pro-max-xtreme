import ctypes
import sys
from pathlib import Path

_LIBHASH_DIR = Path(__file__).resolve().parent / "libhash"

if sys.platform == "win32":
    _hasher = ctypes.CDLL(str(_LIBHASH_DIR / "libhashing.dll"))
elif sys.platform == "darwin":
    _hasher = ctypes.CDLL(str(_LIBHASH_DIR / "libhashing.dylib"))
else:
    _hasher = ctypes.CDLL(str(_LIBHASH_DIR / "libhashing.so"))
_hasher.Argon2.restype = ctypes.POINTER(ctypes.c_ubyte)
_hasher.Argon2.argtypes = [
    ctypes.POINTER(ctypes.c_ubyte),
    ctypes.c_int,
    ctypes.POINTER(ctypes.c_ubyte),
    ctypes.c_int,
]
_hasher.BLAKEhash.restype = ctypes.POINTER(ctypes.c_ubyte)
_hasher.BLAKEhash.argtypes = [
    ctypes.POINTER(ctypes.c_ubyte),
    ctypes.c_int,
    ctypes.c_int,
]

_LIBPASS_DIR = Path(__file__).resolve().parent / "libpass"
if sys.platform == "win32":
    _pass = ctypes.CDLL(str(_LIBPASS_DIR / "libpass.dll"))
elif sys.platform == "darwin":
    _pass = ctypes.CDLL(str(_LIBPASS_DIR / "libpass.dylib"))
else:
    _pass = ctypes.CDLL(str(_LIBPASS_DIR / "libpass.so"))

_pass.cleaninput.restype = None
_pass.cleaninput.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p]
_pass.validate_password.restype = ctypes.c_bool
_pass.validate_password.argtypes = [ctypes.c_char_p, ctypes.c_int]

_get_password_error_mask = getattr(_pass, "get_password_error_mask", None)
if _get_password_error_mask is not None:
    _get_password_error_mask.restype = ctypes.c_int
    _get_password_error_mask.argtypes = []

_get_password_error_message = getattr(_pass, "get_password_error_message", None)
if _get_password_error_message is not None:
    _get_password_error_message.restype = ctypes.c_char_p
    _get_password_error_message.argtypes = [ctypes.c_int]

_get_password_min_length = getattr(_pass, "get_password_min_length", None)
if _get_password_min_length is not None:
    _get_password_min_length.restype = ctypes.c_int
    _get_password_min_length.argtypes = []

_PASSWORD_ERROR_CODE_MAP = {
    0: "missing_uppercase",
    1: "missing_number",
    2: "missing_special_character",
    3: "min_length",
}


# when checking passwords the salt needs to be set to the salt of the username that's being checked against
# non-deterministic without salt
def password_hash(password: str, set_salt: str = ""):
    no_set_salt_bool = True
    salt_bytes = None

    if set_salt:
        salt_bytes = bytes.fromhex(set_salt)

    if salt_bytes and len(salt_bytes) == 16:
        salt_buffer = ctypes.create_string_buffer(salt_bytes, 16)
        no_set_salt_bool = False
    else:
        salt_buffer = ctypes.create_string_buffer(16)

    password_bytes = password.encode()
    val = _hasher.Argon2(
        ctypes.cast(
            ctypes.c_char_p(password_bytes), typ=ctypes.POINTER(ctypes.c_ubyte)
        ),
        len(password),
        ctypes.cast(salt_buffer, ctypes.POINTER(ctypes.c_ubyte)),
        no_set_salt_bool,
    )
    hashedval = bytes(val[i] for i in range(64)).hex()

    if no_set_salt_bool:
        salt = salt_buffer.raw.hex()
        return hashedval, salt

    return hashedval


# deterministic
def blake_hash(message: str, bytes_returned: int = 16):
    message_bytes = message.encode()
    hashed_val = _hasher.BLAKEhash(
        ctypes.cast(ctypes.c_char_p(message_bytes), typ=ctypes.POINTER(ctypes.c_ubyte)),
        len(message),
        bytes_returned,
    )
    return bytes(hashed_val[i] for i in range(bytes_returned)).hex()


def clean_input(dirtyinput: str):
    cleanedinput = ctypes.create_string_buffer(len(dirtyinput) + 1)
    _pass.cleaninput(dirtyinput.encode(), len(dirtyinput), cleanedinput)
    return cleanedinput.value.decode()


def validate(password: str):
    password = clean_input(password)
    valid = _pass.validate_password(password.encode(), len(password))
    return valid


def validate_with_feedback(password: str):
    password = clean_input(password)
    valid = bool(_pass.validate_password(password.encode(), len(password)))
    min_length = int(_get_password_min_length()) if _get_password_min_length else 14

    feedback = {
        "valid": valid,
        "message": "Password does not meet security requirements.",
        "errors": [],
        "min_length": min_length,
    }

    if valid:
        return feedback

    if _get_password_error_mask and _get_password_error_message:
        error_mask = int(_get_password_error_mask())
        for error_index, code in _PASSWORD_ERROR_CODE_MAP.items():
            if error_mask & (1 << error_index):
                raw_message = _get_password_error_message(error_index)
                message = raw_message.decode() if raw_message else "Password policy failed."
                feedback["errors"].append({"code": code, "message": message})

    if not feedback["errors"]:
        if len(password) < min_length:
            feedback["errors"].append(
                {
                    "code": "min_length",
                    "message": f"Password must be at least {min_length} characters long.",
                }
            )
        else:
            feedback["errors"].append(
                {
                    "code": "password_policy_failed",
                    "message": "Password does not meet security requirements.",
                }
            )

    return feedback
