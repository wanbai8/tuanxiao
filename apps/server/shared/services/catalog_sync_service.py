"""从团长开团群消息自动结构化写入产品库与发布记录。"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.catalog_announcement import (
    ANNOUNCE_RE,
    SENDER_MARKERS,
    extract_announcement_product_title,
    is_announcement_sender,
    is_summary_announcement,
    parse_announcement,
    product_in_text,
)
from shared.integrations.catalog_variants import (
    _MARKER_CHAR,
    parse_variant_index_from_announcement,
)
from shared.models.message import Message
from shared.models.product_catalog import CatalogListing, ProductCatalog
from shared.models.subscription import ChatSubscription
from shared.services.catalog_service import CatalogService

log = logging.getLogger(__name__)

_PICKUP_RE = re.compile(r"(欢迎|预定|取货|到店).{0,40}")
_VARIANT_MARKER_RE = re.compile(_MARKER_CHAR)


@dataclass
class CatalogSyncResult:
    scanned: int = 0
    matched: int = 0
    products_updated: int = 0
    listings_created: int = 0
    aliases_added: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def _detail_for_storage(raw: str, parsed) -> str:
    if _VARIANT_MARKER_RE.search(raw):
        return raw.strip()
    return parsed.detail


def _pickup_note(text: str) -> str:
    for line in reversed(text.splitlines()):
        line = line.strip()
        if _PICKUP_RE.search(line):
            return line[:240]
    return ""


def _infer_variant_base(text: str, canonical: str) -> str:
    if "包子" in text:
        return "包子"
    if canonical.endswith("包") and len(canonical) >= 2:
        return canonical[-1] if canonical.endswith("肉包") else canonical
    return ""


def _score_product_match(product: ProductCatalog, text: str) -> int:
    title = extract_announcement_product_title(text)
    score = 0
    if title and product.canonical_name in title:
        score += 200
    if title and product.canonical_name in (title,):
        score += 100
    score += len(product.canonical_name)
    if _VARIANT_MARKER_RE.search(text) and "包" in product.canonical_name:
        score += 30
    return score


def _match_products(products: list[ProductCatalog], text: str) -> list[ProductCatalog]:
    hits = [p for p in products if product_in_text(p.canonical_name, text or "")]
    if len(hits) <= 1:
        return hits
    hits.sort(key=lambda p: _score_product_match(p, text), reverse=True)
    best = hits[0]
    if _score_product_match(best, text) >= _score_product_match(hits[1], text) + 20:
        return [best]
    return hits[:1]


def _resolve_user_ids(db: Session, chat_id: uuid.UUID) -> list[uuid.UUID]:
    rows = db.execute(
        select(ChatSubscription.user_id).where(
            ChatSubscription.chat_id == chat_id,
            ChatSubscription.enabled.is_(True),
        )
    ).scalars()
    return list(dict.fromkeys(rows))


class CatalogSyncService:
    """检测团长开团公告 → 更新 catalog_products + 创建 catalog_listings。"""

    def __init__(self, db: Session):
        self.db = db
        self.catalog = CatalogService(db)

    def process_recent_announcements(
        self,
        *,
        chat_ids: list[uuid.UUID] | None = None,
        lookback_hours: int = 96,
        limit: int = 40,
        dry_run: bool = False,
    ) -> CatalogSyncResult:
        result = CatalogSyncResult()
        since = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)

        synced_ids = set(
            self.db.execute(
                select(CatalogListing.source_message_id).where(
                    CatalogListing.source_message_id.is_not(None)
                )
            ).scalars()
        )

        q = (
            select(Message)
            .where(
                Message.msg_type == "text",
                Message.sent_at >= since,
            )
            .order_by(Message.sent_at.desc())
            .limit(limit * 3)
        )
        if chat_ids:
            q = q.where(Message.chat_id.in_(chat_ids))

        for msg in self.db.execute(q).scalars():
            body = (msg.content or "").strip()
            if not body or msg.id in synced_ids:
                continue
            if not ANNOUNCE_RE.search(body):
                continue
            if is_summary_announcement(body):
                result.skipped += 1
                continue
            if not is_announcement_sender(msg.sender_nickname or ""):
                continue

            result.scanned += 1
            user_ids = _resolve_user_ids(self.db, msg.chat_id)
            if not user_ids:
                result.skipped += 1
                continue

            for user_id in user_ids:
                try:
                    if dry_run:
                        products = list(
                            self.db.execute(
                                select(ProductCatalog).where(
                                    ProductCatalog.user_id == user_id,
                                    ProductCatalog.enabled.is_(True),
                                )
                            ).scalars()
                        )
                        if _match_products(products, body) or extract_announcement_product_title(body):
                            result.matched += 1
                        else:
                            result.skipped += 1
                    else:
                        self._sync_one_message(user_id, msg, body, result)
                except Exception as exc:
                    log.exception("catalog sync msg=%s user=%s", msg.id, user_id)
                    result.errors.append(f"{msg.id}: {exc}")

        if not dry_run and (result.listings_created or result.products_updated):
            self.db.commit()
        return result

    def _sync_one_message(
        self,
        user_id: uuid.UUID,
        msg: Message,
        body: str,
        result: CatalogSyncResult,
    ) -> None:
        products = list(
            self.db.execute(
                select(ProductCatalog).where(
                    ProductCatalog.user_id == user_id,
                    ProductCatalog.enabled.is_(True),
                )
            ).scalars()
        )
        matched = _match_products(products, body)
        if not matched:
            title = extract_announcement_product_title(body)
            if not title:
                result.skipped += 1
                return
            row = self.catalog.create(
                user_id,
                canonical_name=title[:64],
                status="active",
                unit="份",
            )
            matched = [row]
            log.info("自动创建产品 %s ← 公告 %s", title, msg.id)

        for product in matched:
            result.matched += 1
            parsed = parse_announcement(body, product.canonical_name)
            detail = _detail_for_storage(body, parsed)
            pub_at = msg.sent_at
            if pub_at and pub_at.tzinfo is None:
                pub_at = pub_at.replace(tzinfo=timezone.utc)

            from shared.integrations.catalog_announcement_images import resolve_announcement_images
            from shared.services.catalog_announcement_lookup import AnnouncementHit

            hit = AnnouncementHit(
                message_id=msg.id,
                chat_id=msg.chat_id,
                chat_name="",
                sent_at=pub_at,
                title=extract_announcement_product_title(body) or product.canonical_name,
                content=body,
            )
            imgs = resolve_announcement_images(self.db, hit, product.canonical_name)

            update_fields: dict = {
                "last_published_at": pub_at,
                "detail": detail,
            }
            if imgs.cover_image:
                update_fields["cover_image"] = imgs.cover_image
            if imgs.images:
                update_fields["images"] = imgs.images
            if parsed.short_desc:
                update_fields["short_desc"] = parsed.short_desc
            if parsed.spec:
                update_fields["spec"] = parsed.spec
            if parsed.unit_price and float(parsed.unit_price) > 0:
                update_fields["unit_price"] = parsed.unit_price
            if parsed.unit:
                update_fields["unit"] = parsed.unit
            if parsed.tags:
                update_fields["tags"] = parsed.tags

            self.catalog.update(product.id, **update_fields)
            result.products_updated += 1

            from shared.services.catalog_variant_service import CatalogVariantService

            variant_svc = CatalogVariantService(self.db)
            variants = variant_svc.upsert_from_announcement(
                user_id,
                product.id,
                body,
                image_urls=imgs.images or [],
            )
            result.aliases_added += len(variants)

            self.catalog.create_listing(
                user_id,
                product.id,
                chat_id=msg.chat_id,
                status="active",
                published_at=pub_at,
                list_price=parsed.unit_price or product.unit_price,
                pickup_note=_pickup_note(body),
                source_message_id=msg.id,
                announcement=body,
            )
            result.listings_created += 1

            alias_added = 0
            for alias in parsed.aliases:
                try:
                    self.catalog.add_alias(user_id, product.id, alias, source="announcement")
                    alias_added += 1
                except Exception:
                    pass

            variant_map = parse_variant_index_from_announcement(body)
            base = _infer_variant_base(body, product.canonical_name)
            for v in variants:
                try:
                    self.catalog.add_alias(
                        user_id,
                        product.id,
                        v.variant_name,
                        source="announcement",
                        catalog_variant_id=v.id,
                    )
                    alias_added += 1
                except Exception:
                    pass
                if v.marker and base:
                    combo = f"{base}{v.marker}"
                    try:
                        self.catalog.add_alias(
                            user_id,
                            product.id,
                            combo,
                            source="announcement",
                            catalog_variant_id=v.id,
                        )
                        alias_added += 1
                    except Exception:
                        pass
            for marker, name in variant_map.items():
                if any(v.marker == marker for v in variants):
                    continue
                try:
                    self.catalog.add_alias(user_id, product.id, name, source="announcement")
                    alias_added += 1
                except Exception:
                    pass
                if base:
                    combo = f"{base}{marker}"
                    try:
                        self.catalog.add_alias(user_id, product.id, combo, source="announcement")
                        alias_added += 1
                    except Exception:
                        pass

            result.aliases_added += alias_added
            log.info(
                "catalog sync %s ← msg %s listing+aliases(%s)",
                product.canonical_name,
                msg.id,
                alias_added,
            )
