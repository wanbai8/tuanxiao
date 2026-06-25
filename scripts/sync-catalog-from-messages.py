#!/usr/bin/env python3
"""从已入库群消息回填开团公告 → 产品库 + 发布记录。

用法:
  apps/server/.venv/bin/python scripts/sync-catalog-from-messages.py --dry-run
  apps/server/.venv/bin/python scripts/sync-catalog-from-messages.py --lookback-hours 168
"""
from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from shared.db.session import get_session_factory
from shared.services.catalog_sync_service import CatalogSyncService

USER_XIAOMAO = "8932acca-33ea-4dfd-9982-924781e090e0"


def main() -> int:
    parser = argparse.ArgumentParser(description="开团公告结构化同步到产品库")
    parser.add_argument("--user-id", default=USER_XIAOMAO)
    parser.add_argument("--lookback-hours", type=int, default=168, help="回溯小时数")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--dry-run", action="store_true", help="仅扫描统计，不写入")
    args = parser.parse_args()

    db = get_session_factory()()
    try:
        uid = uuid.UUID(args.user_id)
        result = CatalogSyncService(db).process_recent_announcements(
            user_ids=[uid],
            lookback_hours=args.lookback_hours,
            limit=args.limit,
            dry_run=args.dry_run,
            auto_sync_only=False,
        )
        prefix = "(dry-run) " if args.dry_run else ""
        print(
            f"{prefix}scanned={result.scanned} matched={result.matched} "
            f"created={result.products_created} updated={result.products_updated} "
            f"unchanged={result.products_unchanged} listings={result.listings_created} "
            f"aliases={result.aliases_added} skipped={result.skipped}"
        )
        for err in result.errors:
            print(f"  ! {err}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
