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
_pass.numerrors.restype = ctypes.c_int
_pass.min_input_len.restype = ctypes.c_int
NUMERRORS = _pass.numerrors()
class _validate(ctypes.Structure):
    _fields_ = [("valid", ctypes.c_bool),
                ("errors", ctypes.c_bool*NUMERRORS),
                ("numerrors", ctypes.c_int)]
_pass.validate_password.restype = _validate
_pass.validate_password.argtypes = [ctypes.c_char_p,
    ctypes.c_int]
_pass.get_messages.restype = ctypes.POINTER(ctypes.c_char_p)
_error_messages = _pass.get_messages()
# when checking passwords the salt needs to be set to the salt of the username that's being checked against
# non-deterministic without salt
# Hashes a password and optionally reuses a provided salt.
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
# Returns a deterministic BLAKE hash for a message.
def blake_hash(message: str, bytes_returned: int = 16):
    message_bytes = message.encode()
    hashed_val = _hasher.BLAKEhash(
        ctypes.cast(ctypes.c_char_p(message_bytes), typ=ctypes.POINTER(ctypes.c_ubyte)),
        len(message),
        bytes_returned,
    )
    return bytes(hashed_val[i] for i in range(bytes_returned)).hex()

# Removes unsupported characters from input text.
def clean_input(dirtyinput:str):
    cleanedinput = ctypes.create_string_buffer(len(dirtyinput) + 1)
    _pass.cleaninput(dirtyinput.encode(), len(dirtyinput), cleanedinput)
    return cleanedinput.value.decode()

# Validates a password against the native password rules.
def validate(password:str):
    password = clean_input(password)
    valid = _pass.validate_password(password.encode(), len(password))
    error_messages = []
    for i in range(NUMERRORS):
        if valid.errors[i]:
            error_messages.append(_error_messages[i].decode())
    return valid.valid, error_messages

# Returns the minimum allowed password length.
def get_min_input_len():
    min_input_len = _pass.min_input_len()
    return min_input_len
