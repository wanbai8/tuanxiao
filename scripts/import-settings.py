#!/usr/bin/env python3
"""从 config/settings.local.yaml 导入业务配置到 system_settings 表。"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from shared.config import get_settings  # noqa: E402
from shared.schemas.settings import SettingGroupUpdate  # noqa: E402
from shared.services.settings_service import SettingsService  # noqa: E402

GROUPS = ("wechat_mini", "wechat_pay", "app", "qiniu", "wechat_kit")


def main() -> None:
    yaml_path = ROOT / "config" / "settings.local.yaml"
    if not yaml_path.exists():
        print(f"缺少 {yaml_path}，可从 baozi-supply-system 的 system_config 导出", file=sys.stderr)
        sys.exit(1)

    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    engine = create_engine(get_settings().database_url)
    with Session(engine) as db:
        svc = SettingsService(db)
        svc.ensure_seed()
        for group in GROUPS:
            values = data.get(group)
            if not values:
                continue
            svc.update_group(group, SettingGroupUpdate(values=values))
            print(f"  ✓ {group}")
    print("导入完成")


if __name__ == "__main__":
    main()
