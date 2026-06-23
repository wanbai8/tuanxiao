import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from shared.config import get_settings


def _fernet() -> Fernet | None:
    key = get_settings().encryption_key.strip()
    if not key:
        # 开发环境：由 app_secret 派生固定密钥（生产务必设置 ENCRYPTION_KEY）
        derived = hashlib.sha256(get_settings().app_secret.encode()).digest()
        key = base64.urlsafe_b64encode(derived)
    else:
        key = key.encode() if isinstance(key, str) else key
    return Fernet(key)


def encrypt_value(plain: str) -> str:
    if not plain:
        return ""
    f = _fernet()
    assert f is not None
    return f.encrypt(plain.encode()).decode()


def decrypt_value(cipher: str) -> str:
    if not cipher:
        return ""
    f = _fernet()
    assert f is not None
    try:
        return f.decrypt(cipher.encode()).decode()
    except InvalidToken:
        return ""


def mask_secret(value: str, visible: int = 4) -> str:
    if not value:
        return ""
    if len(value) <= visible * 2:
        return "*" * len(value)
    return value[:visible] + "*" * (len(value) - visible * 2) + value[-visible:]
