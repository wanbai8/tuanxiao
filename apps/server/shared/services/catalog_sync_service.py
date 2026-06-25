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
    extract_announcement_product_title,
    is_announcement_sender,
    is_summary_announcement,
    parse_announcement,
    product_in_text,
)
from shared.integrations.catalog_announcement_images import AnnouncementImages
from shared.integrations.catalog_product_diff import (
    DesiredProductState,
    build_update_fields,
    diff_product,
)
from shared.integrations.catalog_variants import (
    _MARKER_CHAR,
    normalize_marker,
    parse_variant_index_from_announcement,
    parse_variant_rows_from_announcement,
)
from shared.models.catalog_sync_log import CatalogSyncLog
from shared.models.message import Message
from shared.models.product_catalog import CatalogListing, ProductCatalog
from shared.models.subscription import ChatSubscription
from shared.models.user import User
from shared.services.catalog_service import CatalogService

log = logging.getLogger(__name__)

_PICKUP_RE = re.compile(r"(欢迎|预定|取货|到店).{0,40}")
_VARIANT_MARKER_RE = re.compile(_MARKER_CHAR)


@dataclass
class CatalogSyncResult:
    scanned: int = 0
    matched: int = 0
    products_created: int = 0
    products_updated: int = 0
    products_unchanged: int = 0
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


def _user_auto_sync_enabled(db: Session, user_id: uuid.UUID) -> bool:
    user = db.get(User, user_id)
    return bool(user and user.catalog_auto_sync)


def _chat_auto_sync_enabled(db: Session, user_id: uuid.UUID, chat_id: uuid.UUID) -> bool:
    if not _user_auto_sync_enabled(db, user_id):
        return False
    sub = db.execute(
        select(ChatSubscription).where(
            ChatSubscription.user_id == user_id,
            ChatSubscription.chat_id == chat_id,
            ChatSubscription.enabled.is_(True),
        )
    ).scalar_one_or_none()
    if sub is None:
        return False
    if sub.catalog_auto_sync is not None:
        return bool(sub.catalog_auto_sync)
    return True


class CatalogSyncService:
    """检测团长开团公告 → 比对产品库 → 更新/新建 + 创建 catalog_listings。"""

    def __init__(self, db: Session):
        self.db = db
        self.catalog = CatalogService(db)

    def process_recent_announcements(
        self,
        *,
        user_ids: list[uuid.UUID] | None = None,
        chat_ids: list[uuid.UUID] | None = None,
        lookback_hours: int = 96,
        limit: int = 40,
        dry_run: bool = False,
        auto_sync_only: bool = True,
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
            resolved_users = _resolve_user_ids(self.db, msg.chat_id)
            if not resolved_users:
                result.skipped += 1
                continue

            for uid in resolved_users:
                if user_ids is not None and uid not in user_ids:
                    continue
                if auto_sync_only and not _chat_auto_sync_enabled(self.db, uid, msg.chat_id):
                    continue
                try:
                    if dry_run:
                        products = list(
                            self.db.execute(
                                select(ProductCatalog).where(
                                    ProductCatalog.user_id == uid,
                                    ProductCatalog.enabled.is_(True),
                                )
                            ).scalars()
                        )
                        if _match_products(products, body) or extract_announcement_product_title(body):
                            result.matched += 1
                        else:
                            result.skipped += 1
                    else:
                        self._sync_one_message(uid, msg, body, result)
                except Exception as exc:
                    log.exception("catalog sync msg=%s user=%s", msg.id, uid)
                    result.errors.append(f"{msg.id}: {exc}")
                    self._write_log(
                        uid,
                        msg,
                        action="skipped",
                        error=str(exc),
                    )

        return result

    def _write_log(
        self,
        user_id: uuid.UUID,
        msg: Message,
        *,
        action: str,
        catalog_id: uuid.UUID | None = None,
        listing_id: uuid.UUID | None = None,
        changed_fields: list[str] | None = None,
        error: str = "",
    ) -> None:
        row = CatalogSyncLog(
            id=uuid.uuid4(),
            user_id=user_id,
            message_id=msg.id,
            chat_id=msg.chat_id,
            catalog_id=catalog_id,
            listing_id=listing_id,
            action=action,
            changed_fields=list(changed_fields or []),
            error=error or "",
        )
        self.db.add(row)
        self.db.commit()

    def _build_desired(
        self,
        body: str,
        product: ProductCatalog,
        *,
        imgs,
        parsed,
        detail: str,
    ) -> DesiredProductState:
        default_spec = (parsed.spec or "").split("；")[0].strip()
        variant_rows = parse_variant_rows_from_announcement(body, default_spec=default_spec)
        return DesiredProductState(
            spec=parsed.spec or "",
            unit=parsed.unit or product.unit or "份",
            unit_price=float(parsed.unit_price or 0),
            short_desc=parsed.short_desc or "",
            detail=detail,
            cover_image=imgs.cover_image or "",
            images=list(imgs.images or []),
            tags=list(parsed.tags or []),
            variant_rows=variant_rows,
        )

    def _sync_one_message(
        self,
        user_id: uuid.UUID,
        msg: Message,
        body: str,
        result: CatalogSyncResult,
    ) -> None:
        from shared.integrations.catalog_announcement_images import resolve_announcement_images
        from shared.services.catalog_announcement_lookup import AnnouncementHit
        from shared.services.catalog_variant_service import CatalogVariantService

        products = list(
            self.db.execute(
                select(ProductCatalog).where(
                    ProductCatalog.user_id == user_id,
                    ProductCatalog.enabled.is_(True),
                )
            ).scalars()
        )
        matched = _match_products(products, body)
        created = False
        if not matched:
            title = extract_announcement_product_title(body)
            if not title:
                result.skipped += 1
                self._write_log(user_id, msg, action="skipped", error="no_title")
                return
            row = self.catalog.create(
                user_id,
                canonical_name=title[:64],
                status="active",
                unit="份",
            )
            matched = [row]
            created = True
            result.products_created += 1
            log.info("自动创建产品 %s ← 公告 %s", title, msg.id)

        for product in matched:
            result.matched += 1
            parsed = parse_announcement(body, product.canonical_name)
            detail = _detail_for_storage(body, parsed)
            pub_at = msg.sent_at
            if pub_at and pub_at.tzinfo is None:
                pub_at = pub_at.replace(tzinfo=timezone.utc)

            hit = AnnouncementHit(
                message_id=msg.id,
                chat_id=msg.chat_id,
                chat_name="",
                sent_at=pub_at,
                title=extract_announcement_product_title(body) or product.canonical_name,
                content=body,
            )
            imgs = resolve_announcement_images(self.db, hit, product.canonical_name)
            if not created and (product.images or product.cover_image):
                new_imgs = list(imgs.images or [])
                old_imgs = list(product.images or [])
                if old_imgs and (not new_imgs or len(new_imgs) < len(old_imgs)):
                    imgs = AnnouncementImages(
                        cover_image=product.cover_image or imgs.cover_image,
                        images=old_imgs,
                    )
            desired = self._build_desired(body, product, imgs=imgs, parsed=parsed, detail=detail)

            variant_svc = CatalogVariantService(self.db)
            existing_variants = variant_svc.list_for_product(product.id)

            if created:
                action = "created"
                changed_fields: list[str] = ["all"]
                update_fields: dict = {
                    "detail": desired.detail,
                }
                if desired.spec:
                    update_fields["spec"] = desired.spec
                if desired.short_desc:
                    update_fields["short_desc"] = desired.short_desc
                if desired.unit:
                    update_fields["unit"] = desired.unit
                if desired.unit_price > 0:
                    update_fields["unit_price"] = desired.unit_price
                if desired.cover_image:
                    update_fields["cover_image"] = desired.cover_image
                if desired.images:
                    update_fields["images"] = desired.images
                if desired.tags:
                    update_fields["tags"] = desired.tags
                self.catalog.update(product.id, **update_fields)
                variants = variant_svc.upsert_from_announcement(
                    user_id,
                    product.id,
                    body,
                    image_urls=imgs.images or [],
                )
            else:
                diff = diff_product(product, existing_variants, desired)
                if diff.is_consistent:
                    action = "unchanged"
                    changed_fields = []
                    variants = existing_variants
                    result.products_unchanged += 1
                else:
                    action = "updated"
                    changed_fields = diff.changed_fields
                    update_fields = build_update_fields(product, desired, diff)
                    if update_fields:
                        self.catalog.update(product.id, **update_fields)
                    result.products_updated += 1
                    variants = variant_svc.upsert_from_announcement(
                        user_id,
                        product.id,
                        body,
                        image_urls=imgs.images or [],
                    )

            listing = self.catalog.create_listing(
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
            if action in ("created", "updated"):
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
                variants_by_marker = {
                    normalize_marker(v.marker): v for v in variants if v.marker
                }
                for marker, name in variant_map.items():
                    v = variants_by_marker.get(normalize_marker(marker))
                    if v is None:
                        v = next((x for x in variants if x.variant_name == name), None)
                    if v is None:
                        continue
                    try:
                        self.catalog.add_alias(
                            user_id,
                            product.id,
                            name,
                            source="announcement",
                            catalog_variant_id=v.id,
                        )
                        alias_added += 1
                    except Exception:
                        pass
                    if base:
                        combo = f"{base}{marker}"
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

            result.aliases_added += alias_added
            self._write_log(
                user_id,
                msg,
                action=action,
                catalog_id=product.id,
                listing_id=listing.id,
                changed_fields=changed_fields,
            )
            log.info(
                "catalog sync %s action=%s msg=%s listing=%s aliases=%s",
                product.canonical_name,
                action,
                msg.id,
                listing.id,
                alias_added,
            )
