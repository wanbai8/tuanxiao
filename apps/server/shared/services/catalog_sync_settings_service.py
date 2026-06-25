"""团长产品库自动同步开关与日志查询。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from shared.models.catalog_sync_log import CatalogSyncLog
from shared.models.user import User


class CatalogSyncSettingsService:
    def __init__(self, db: Session):
        self.db = db

    def get_settings(self, user_id: uuid.UUID) -> dict:
        user = self.db.get(User, user_id)
        if user is None:
            raise ValueError("user not found")
        last_run_at = self.db.execute(
            select(func.max(CatalogSyncLog.created_at)).where(CatalogSyncLog.user_id == user_id)
        ).scalar_one_or_none()
        return {
            "enabled": bool(user.catalog_auto_sync),
            "enabled_at": user.catalog_auto_sync_at,
            "last_run_at": last_run_at,
            "last_summary": self._summarize_since(user_id, last_run_at),
        }

    def set_enabled(self, user_id: uuid.UUID, enabled: bool) -> dict:
        user = self.db.get(User, user_id)
        if user is None:
            raise ValueError("user not found")
        user.catalog_auto_sync = enabled
        if enabled:
            user.catalog_auto_sync_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(user)
        return self.get_settings(user_id)

    def list_auto_sync_user_ids(self) -> list[uuid.UUID]:
        return list(
            self.db.execute(
                select(User.id).where(User.catalog_auto_sync.is_(True), User.status == "active")
            ).scalars()
        )

    def _summarize_since(self, user_id: uuid.UUID, since: datetime | None) -> dict | None:
        if since is None:
            return None
        rows = list(
            self.db.execute(
                select(CatalogSyncLog.action).where(
                    CatalogSyncLog.user_id == user_id,
                    CatalogSyncLog.created_at >= since - _summary_window(),
                )
            ).scalars()
        )
        if not rows:
            return None
        summary = {
            "created": 0,
            "updated": 0,
            "unchanged": 0,
            "listings": 0,
            "skipped": 0,
        }
        for action in rows:
            if action == "created":
                summary["created"] += 1
                summary["listings"] += 1
            elif action == "updated":
                summary["updated"] += 1
                summary["listings"] += 1
            elif action == "unchanged":
                summary["unchanged"] += 1
                summary["listings"] += 1
            elif action == "skipped":
                summary["skipped"] += 1
        return summary

    def list_logs(self, user_id: uuid.UUID, *, limit: int = 50, offset: int = 0) -> list[dict]:
        from shared.models.product_catalog import ProductCatalog

        rows = self.db.execute(
            select(CatalogSyncLog, ProductCatalog.canonical_name)
            .outerjoin(ProductCatalog, ProductCatalog.id == CatalogSyncLog.catalog_id)
            .where(CatalogSyncLog.user_id == user_id)
            .order_by(CatalogSyncLog.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return [
            {
                "id": str(log.id),
                "action": log.action,
                "created_at": log.created_at,
                "catalog_id": str(log.catalog_id) if log.catalog_id else None,
                "catalog_name": name or "",
                "chat_id": str(log.chat_id) if log.chat_id else None,
                "message_id": str(log.message_id) if log.message_id else None,
                "listing_id": str(log.listing_id) if log.listing_id else None,
                "changed_fields": list(log.changed_fields or []),
                "error": log.error or "",
            }
            for log, name in rows
        ]


def _summary_window():
    from datetime import timedelta

    return timedelta(minutes=5)
