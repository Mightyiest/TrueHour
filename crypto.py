import os
import sys
import re
import socket
import platform
import subprocess
import hashlib
import base64
import logging
import functools

logger = logging.getLogger(__name__)

# Bounded in-memory map from hardware-UUID derived macOS key -> legacy fallback keys
# for seamless decryption-only migration of pre-fix macOS encrypted settings.
_DARWIN_LEGACY_KEY_MAP: dict[str, list[str]] = {}
_DARWIN_LEGACY_MAP_MAX = 64


@functools.lru_cache(maxsize=1)
def _get_darwin_machine_id() -> str:
    """Return a stable macOS hardware UUID (IOPlatformUUID), falling back to hostname."""
    try:
        result = subprocess.run(
            ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if result.returncode == 0 and result.stdout:
            match = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', result.stdout)
            if match:
                uuid_val = match.group(1).strip()
                if uuid_val:
                    return uuid_val
    except Exception as e:
        logger.debug("Failed to read IOPlatformUUID via ioreg: %s", e)

    try:
        host = socket.gethostname()
        if host:
            return host
    except Exception:
        pass

    return platform.node() or "default_host"


def _get_legacy_darwin_key(seed: str) -> str:
    """Derives the legacy macOS key (HOSTNAME env or 'default_host') for migration."""
    if not seed:
        return "default_key_seed"
    legacy_id = os.environ.get("COMPUTERNAME", "") or os.environ.get(
        "HOSTNAME", "default_host"
    )
    combined = f"{seed}:{legacy_id}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def _get_portable_key(seed: str) -> str:
    """Derives a portable machine-independent encryption key using only the user seed (for cloud/cross-pc backups)."""
    if not seed:
        return "default_portable_seed"
    combined = f"TrueHourPortable:{seed}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def _get_secure_key(seed: str) -> str:
    """Derives a machine-bound encryption key using a stable platform machine ID."""
    if not seed:
        logger.warning("_get_secure_key called with empty seed; falling back to default key seed.")
        return "default_key_seed"
    if sys.platform == "darwin":
        machine_id = _get_darwin_machine_id()
        combined = f"{seed}:{machine_id}"
        derived = hashlib.sha256(combined.encode("utf-8")).hexdigest()

        # Record legacy macOS keys (HOSTNAME env and 'default_host') for decryption migration
        legacy_candidates = []
        legacy_env_key = _get_legacy_darwin_key(seed)
        if legacy_env_key != derived:
            legacy_candidates.append(legacy_env_key)
        default_host_key = hashlib.sha256(
            f"{seed}:default_host".encode("utf-8")
        ).hexdigest()
        if default_host_key != derived and default_host_key not in legacy_candidates:
            legacy_candidates.append(default_host_key)

        if legacy_candidates:
            if (
                derived not in _DARWIN_LEGACY_KEY_MAP
                and len(_DARWIN_LEGACY_KEY_MAP) >= _DARWIN_LEGACY_MAP_MAX
            ):
                try:
                    _DARWIN_LEGACY_KEY_MAP.pop(next(iter(_DARWIN_LEGACY_KEY_MAP)))
                except Exception:
                    _DARWIN_LEGACY_KEY_MAP.clear()
            _DARWIN_LEGACY_KEY_MAP[derived] = legacy_candidates

        return derived

    machine_id = os.environ.get("COMPUTERNAME", "") or os.environ.get(
        "HOSTNAME", "default_host"
    )
    combined = f"{seed}:{machine_id}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def _get_password_key(
    password: str, salt: bytes = None, iterations: int = 600000
) -> str:
    """Derives a portable encryption key derived purely from a user-provided password using PBKDF2HMAC (CodeQL compliant)."""
    if not password:
        return "default_password_seed"
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes

    effective_salt = salt if salt is not None else b"TrueHour_Password_Salt_Fixed"
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=effective_salt,
        iterations=iterations,
    )
    derived = kdf.derive(password.encode("utf-8"))
    return derived.hex()


def _get_password_key_legacy(data: str) -> str:
    """Legacy SHA-256 key derivation to support old backups."""
    if not data:
        return "default_password_seed"
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


@functools.lru_cache(maxsize=32)
def _derive_fernet_key(
    key_seed: str, salt: bytes = None, iterations: int = 600000
) -> bytes:
    """Derives a 32-byte key suitable for Fernet from the hex key_seed."""
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes

    effective_salt = salt if salt is not None else b"TrueHour_Fixed_Salt_1337"
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=effective_salt,
        iterations=iterations,
    )
    return base64.urlsafe_b64encode(kdf.derive(key_seed.encode("utf-8")))


def _encrypt_string(plain_text: str, key: str, salt: bytes = None) -> str:
    """Encrypts a string using Fernet and base64 encodes the result, prefixing with 'v2:'."""
    if not plain_text:
        return ""
    try:
        from cryptography.fernet import Fernet

        fernet_key = _derive_fernet_key(key, salt=salt, iterations=600000)
        f = Fernet(fernet_key)
        enc_bytes = f.encrypt(plain_text.encode("utf-8"))
        return "v2:" + enc_bytes.decode("utf-8")
    except Exception as e:
        logger.error("Encryption failed in _encrypt_string: %s", e)
        return ""


def _decrypt_string(
    cipher_text: str, key: str, salt: bytes = None, allow_legacy_xor: bool = False
) -> str:
    """Decrypts a Fernet (v2) or legacy XOR encrypted string."""
    if not cipher_text:
        return ""
    if cipher_text.startswith("v2:"):
        from cryptography.fernet import Fernet

        raw_payload = cipher_text[3:].encode("utf-8")

        # Attempt 1: Current standard 600,000 PBKDF2 iterations
        try:
            fernet_key = _derive_fernet_key(key, salt=salt, iterations=600000)
            f = Fernet(fernet_key)
            dec_bytes = f.decrypt(raw_payload)
            return dec_bytes.decode("utf-8")
        except Exception:
            pass

        # Attempt 2: Legacy 100,000 PBKDF2 iterations (for backward compatibility with existing local settings)
        try:
            fernet_key_legacy = _derive_fernet_key(key, salt=salt, iterations=100000)
            f_legacy = Fernet(fernet_key_legacy)
            dec_bytes = f_legacy.decrypt(raw_payload)
            return dec_bytes.decode("utf-8")
        except Exception:
            pass

        # Attempt 3 (macOS migration): Decryption-only fallback for data encrypted before IOPlatformUUID
        if sys.platform == "darwin":
            for legacy_key in _DARWIN_LEGACY_KEY_MAP.get(key, ()):
                for iters in (600000, 100000):
                    try:
                        fernet_key_mac = _derive_fernet_key(
                            legacy_key, salt=salt, iterations=iters
                        )
                        dec_bytes = Fernet(fernet_key_mac).decrypt(raw_payload)
                        logger.debug(
                            "Decrypted macOS data using legacy machine key fallback."
                        )
                        return dec_bytes.decode("utf-8")
                    except Exception:
                        continue

        logger.error("Fernet decryption failed in _decrypt_string: Invalid key or corrupt ciphertext")
        return ""
    elif allow_legacy_xor:
        # Legacy XOR cipher fallback (explicit opt-in only)
        try:
            raw_bytes = base64.b64decode(cipher_text)
            key_bytes = key.encode("utf-8")
            key_len = len(key_bytes)
            plain_bytes = bytearray(
                b ^ key_bytes[i % key_len] for i, b in enumerate(raw_bytes)
            )
            return plain_bytes.decode("utf-8")
        except Exception as e:
            logger.error("Legacy XOR decryption failed: %s", e)
            return ""
    else:
        logger.warning("Unrecognized ciphertext format and legacy XOR disabled.")
        return ""

