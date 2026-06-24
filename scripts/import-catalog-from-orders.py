#!/usr/bin/env python3
"""从已验收 order_lines 去重品名，生成团长产品库初始数据。"""
from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from sqlalchemy import select

from analyzer.trust import TRUSTED_REVIEW_STATUSES
from shared.db.session import get_session_factory
from shared.models.order_line import OrderLine
from shared.models.subscription import ChatSubscription
from shared.services.catalog_service import CatalogService


def main() -> int:
    parser = argparse.ArgumentParser(description="导入产品库")
    parser.add_argument("--user-id", required=True, help="团长 UUID")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    user_id = uuid.UUID(args.user_id)

    db = get_session_factory()()
    try:
        chat_ids = list(
            db.execute(
                select(ChatSubscription.chat_id).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.enabled.is_(True),
                )
            ).scalars()
        )
        if not chat_ids:
            print("无订阅群")
            return 1

        names = list(
            db.execute(
                select(OrderLine.product_name)
                .where(
                    OrderLine.chat_id.in_(chat_ids),
                    OrderLine.deleted_at.is_(None),
                    OrderLine.review_status.in_(tuple(TRUSTED_REVIEW_STATUSES)),
                )
                .distinct()
                .order_by(OrderLine.product_name)
            ).scalars()
        )
        svc = CatalogService(db)
        existing = {c.canonical_name for c in svc.list_for_user(user_id)}
        created = 0
        for name in names:
            n = (name or "").strip()
            if not n or n in existing:
                continue
            if args.dry_run:
                print(f"would create: {n}")
            else:
                svc.create(user_id, canonical_name=n)
            existing.add(n)
            created += 1
        print(f"{'would create' if args.dry_run else 'created'} {created} products")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
