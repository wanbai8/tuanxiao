"""七牛云上传（与 baozi-supply-system QiniuService 对齐）。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import hashlib
import os
import time
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from shared.services.settings_service import SettingsService

REGION_UPLOAD_HOST = {
    "z0": "https://up.qiniup.com",
    "z1": "https://up-z1.qiniup.com",
    "z2": "https://up-z2.qiniup.com",
    "na0": "https://up-na0.qiniup.com",
    "as0": "https://up-as0.qiniup.com",
}

REGION_ALIASES = {
    "z0": "z0",
    "z1": "z1",
    "z2": "z2",
    "na0": "na0",
    "as0": "as0",
    "cn-east-1": "z0",
    "cn-north-1": "z1",
    "cn-south-1": "z2",
    "south": "z2",
    "huanan": "z2",
    "guangdong": "z2",
    "华南": "z2",
}

ALLOWED_EXT = frozenset({"jpg", "jpeg", "png", "gif", "webp", "bmp"})


class QiniuNotConfiguredError(RuntimeError):
    pass


@dataclass(frozen=True)
class QiniuConfig:
    enabled: bool
    access_key: str
    secret_key: str
    bucket: str
    region: str
    upload_url: str
    public_url_base: str
    key_prefix: str
    token_expire_seconds: int

    @property
    def is_ready(self) -> bool:
        return self.enabled and bool(self.access_key and self.secret_key and self.bucket)


@dataclass(frozen=True)
class QiniuUploadToken:
    token: str
    key: str
    upload_url: str
    public_url: str


def _make_upload_token(access_key: str, secret_key: str, bucket: str, key: str, expires: int) -> str:
    deadline = int(time.time()) + expires
    policy = {"scope": f"{bucket}:{key}", "deadline": deadline}
    encoded_policy = base64.urlsafe_b64encode(json.dumps(policy).encode("utf-8"))
    sign = hmac.new(secret_key.encode("utf-8"), encoded_policy, hashlib.sha1).digest()
    encoded_sign = base64.urlsafe_b64encode(sign).decode("utf-8")
    return f"{access_key}:{encoded_sign}:{encoded_policy.decode('utf-8')}"


def load_qiniu_config(db: Session | None = None) -> QiniuConfig:
    values: dict[str, str] = {}
    if db is not None:
        values = SettingsService(db).get_plain_values("qiniu")

    def pick(key: str, env_key: str, default: str = "") -> str:
        return (values.get(key) or os.environ.get(env_key) or default).strip()

    enabled_raw = pick("enabled", "QINIU_ENABLED", "false").lower()
    expire_raw = pick("token_expire_seconds", "QINIU_TOKEN_EXPIRE_SECONDS", "600")
    try:
        expire = int(expire_raw)
    except ValueError:
        expire = 600

    return QiniuConfig(
        enabled=enabled_raw in ("1", "true", "yes", "on"),
        access_key=pick("access_key", "QINIU_ACCESS_KEY"),
        secret_key=pick("secret_key", "QINIU_SECRET_KEY"),
        bucket=pick("bucket", "QINIU_BUCKET"),
        region=pick("region", "QINIU_REGION", "z2"),
        upload_url=pick("upload_url", "QINIU_UPLOAD_URL"),
        public_url_base=pick("public_url_base", "QINIU_PUBLIC_URL_BASE", "https://f.sx.o8o.work"),
        key_prefix=pick("key_prefix", "QINIU_KEY_PREFIX", "tuanxiao"),
        token_expire_seconds=max(60, min(3600, expire)),
    )


def normalize_ext(raw: str | None) -> str:
    e = (raw or "jpg").strip().lower().lstrip(".")
    return e if e in ALLOWED_EXT else "jpg"


def normalize_region(raw: str) -> str:
    t = (raw or "z0").strip()
    return REGION_ALIASES.get(t) or REGION_ALIASES.get(t.lower()) or "z0"


def trim_prefix(raw: str) -> str:
    s = (raw or "uploads").strip().strip("/")
    return s or "uploads"


def resolve_upload_url(cfg: QiniuConfig) -> str:
    if cfg.upload_url:
        return cfg.upload_url
    region = normalize_region(cfg.region)
    return REGION_UPLOAD_HOST.get(region, REGION_UPLOAD_HOST["z0"])


def public_url_for(cfg: QiniuConfig, object_key: str) -> str:
    base = (cfg.public_url_base or "").strip().rstrip("/")
    if not base:
        return ""
    return f"{base}/{object_key.lstrip('/')}"


def issue_upload_token(
    cfg: QiniuConfig,
    *,
    scope: str,
    file_ext: str | None = None,
    user_id: str | None = None,
) -> QiniuUploadToken:
    if not cfg.is_ready:
        raise QiniuNotConfiguredError("七牛未启用或密钥未配置")

    ext = normalize_ext(file_ext)
    day = date.today().isoformat()
    prefix = trim_prefix(cfg.key_prefix)

    if scope == "avatar" and user_id:
        safe_uid = "".join(c for c in user_id if c.isalnum() or c in "-_") or "anonymous"
        object_key = f"{prefix}/avatars/{safe_uid}/{uuid.uuid4().hex}.{ext}"
    elif scope == "catalog":
        object_key = f"{prefix}/catalog/{day}/{uuid.uuid4().hex}.{ext}"
    else:
        object_key = f"{prefix}/products/{day}/{uuid.uuid4().hex}.{ext}"

    token = _make_upload_token(
        cfg.access_key,
        cfg.secret_key,
        cfg.bucket,
        object_key,
        cfg.token_expire_seconds,
    )
    upload_url = resolve_upload_url(cfg)
    return QiniuUploadToken(
        token=token,
        key=object_key,
        upload_url=upload_url,
        public_url=public_url_for(cfg, object_key),
    )


def upload_local_file(cfg: QiniuConfig, local_path: str | Path, *, object_key: str | None = None) -> str:
    if not cfg.is_ready:
        raise QiniuNotConfiguredError("七牛未启用或密钥未配置")
    path = Path(local_path)
    if not path.is_file():
        raise FileNotFoundError(f"文件不存在: {path}")

    ext = normalize_ext(path.suffix)
    data = path.read_bytes()
    if object_key is None:
        prefix = trim_prefix(cfg.key_prefix)
        file_hash = hashlib.md5(data).hexdigest()
        object_key = f"{prefix}/catalog/by-hash/{file_hash}.{ext}"

    url = public_url_for(cfg, object_key)
    if url:
        try:
            head = httpx.head(url, timeout=10.0, follow_redirects=True, trust_env=False)
            if head.status_code == 200:
                return url
        except httpx.HTTPError:
            pass

    token = _make_upload_token(
        cfg.access_key,
        cfg.secret_key,
        cfg.bucket,
        object_key,
        cfg.token_expire_seconds,
    )
    upload_url = resolve_upload_url(cfg)
    resp = httpx.post(
        upload_url,
        data={"token": token, "key": object_key},
        files={"file": (path.name, data, "application/octet-stream")},
        timeout=120.0,
        trust_env=False,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"七牛上传失败 HTTP {resp.status_code}: {resp.text[:200]}")
    url = public_url_for(cfg, object_key)
    if not url:
        raise RuntimeError("未配置 qiniu.public_url_base")
    return url
