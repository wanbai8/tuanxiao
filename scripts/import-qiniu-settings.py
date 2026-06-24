#!/usr/bin/env python3
"""从 config/.env.qiniu 或 baozi-supply-system 同步七牛配置到 system_settings。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from shared.config import get_settings
from shared.schemas.settings import SettingGroupUpdate
from shared.services.settings_service import SettingsService

BAOZI_ENV = Path.home() / "source/self/baozi-supply-system/apps/miniapp/.env.qiniu"
LOCAL_ENV = ROOT / "config" / ".env.qiniu"


def load_qiniu_env() -> dict[str, str]:
    for path in (LOCAL_ENV, BAOZI_ENV):
        if path.is_file():
            raw = dotenv_values(path)
            print(f"读取 {path}")
            return {k: (v or "").strip() for k, v in raw.items() if v}
    return {}


def main() -> int:
    env = load_qiniu_env()
    if not env:
        print("未找到 config/.env.qiniu 或 baozi .env.qiniu", file=sys.stderr)
        return 1

    zone = env.get("QINIU_ZONE") or env.get("QINIU_REGION") or "z2"
    values = {
        "enabled": "true",
        "access_key": env.get("QINIU_ACCESS_KEY", ""),
        "secret_key": env.get("QINIU_SECRET_KEY", ""),
        "bucket": env.get("QINIU_BUCKET", ""),
        "region": zone,
        "upload_url": env.get("QINIU_UPLOAD_URL", ""),
        "public_url_base": env.get("QINIU_PUBLIC_URL_BASE", "https://f.sx.o8o.work"),
        "key_prefix": env.get("QINIU_KEY_PREFIX", "tuanxiao"),
        "token_expire_seconds": env.get("QINIU_TOKEN_EXPIRE_SECONDS", "600"),
    }
    if not values["access_key"] or not values["secret_key"] or not values["bucket"]:
        print("七牛密钥或 bucket 不完整", file=sys.stderr)
        return 1

    engine = create_engine(get_settings().database_url)
    with Session(engine) as db:
        svc = SettingsService(db)
        svc.ensure_seed()
        svc.update_group("qiniu", SettingGroupUpdate(values=values))
    print("七牛配置已写入 system_settings（group=qiniu）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
