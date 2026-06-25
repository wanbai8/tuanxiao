"""小程序团长端 — 产品库与发布。"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from api.deps import get_current_leader, get_database
from shared.models.product_catalog import CatalogListing, ProductCatalog
from shared.models.user import User
from shared.schemas.catalog import (
    AliasCreateRequest,
    AliasOut,
    CatalogAnnouncementPreview,
    CatalogAnnouncementSummary,
    CatalogListingBody,
    CatalogListingOut,
    CatalogListingUpdate,
    CatalogProductBody,
    CatalogProductOut,
    CatalogProductUpdate,
    CatalogSyncLogOut,
    CatalogSyncRunResult,
    CatalogSyncSettingsOut,
    CatalogSyncSettingsUpdate,
    CatalogVariantBatchUpdate,
    CatalogVariantOut,
)
from shared.integrations.catalog_announcement_images import resolve_announcement_images
from shared.services.catalog_announcement_lookup import (
    find_announcement_for_product,
    list_recent_announcements,
    preview_product_fields,
)
from shared.services.catalog_service import CatalogService
from shared.services.catalog_sync_service import CatalogSyncService
from shared.services.catalog_sync_settings_service import CatalogSyncSettingsService
from shared.services.catalog_variant_service import CatalogVariantService

router = APIRouter(prefix="/catalog", tags=["mini-catalog"])


def _product_out(row: ProductCatalog) -> CatalogProductOut:
    return CatalogProductOut(
        id=str(row.id),
        user_id=str(row.user_id),
        canonical_name=row.canonical_name,
        sku_code=row.sku_code or "",
        spec=row.spec or "",
        category=row.category or "",
        unit=row.unit or "份",
        unit_price=float(row.unit_price or 0),
        cost_price=float(row.cost_price or 0),
        cover_image=row.cover_image or "",
        images=list(row.images or []),
        short_desc=row.short_desc or "",
        detail=row.detail or "",
        tags=list(row.tags or []),
        is_weighted=bool(row.is_weighted),
        min_qty=int(row.min_qty or 1),
        step_qty=int(row.step_qty or 1),
        max_qty_per_user=row.max_qty_per_user,
        status=row.status or "active",
        remark=row.remark or "",
        enabled=row.enabled,
        sort_order=row.sort_order,
        last_published_at=row.last_published_at,
        publish_count=int(row.publish_count or 0),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _listing_out(row: CatalogListing) -> CatalogListingOut:
    return CatalogListingOut(
        id=str(row.id),
        user_id=str(row.user_id),
        catalog_id=str(row.catalog_id),
        chat_id=str(row.chat_id) if row.chat_id else None,
        publish_seq=int(row.publish_seq or 1),
        list_price=float(row.list_price or 0),
        max_total_qty=row.max_total_qty,
        sold_qty=int(row.sold_qty or 0),
        max_qty_per_user=row.max_qty_per_user,
        status=row.status or "draft",
        published_at=row.published_at,
        ended_at=row.ended_at,
        pickup_note=row.pickup_note or "",
        source_message_id=str(row.source_message_id) if row.source_message_id else None,
        announcement=row.announcement or "",
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/products", response_model=list[CatalogProductOut])
def list_products(
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> list[CatalogProductOut]:
    rows = CatalogService(db).list_for_user(user.id)
    return [_product_out(r) for r in rows]


@router.get("/products/{product_id}", response_model=CatalogProductOut)
def get_product(
    product_id: str,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogProductOut:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    return _product_out(row)


@router.post("/products", response_model=CatalogProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    body: CatalogProductBody,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogProductOut:
    row = CatalogService(db).create(user.id, **body.model_dump())
    return _product_out(row)


@router.put("/products/{product_id}", response_model=CatalogProductOut)
def update_product(
    product_id: str,
    body: CatalogProductUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogProductOut:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    updated = CatalogService(db).update(UUID(product_id), **body.model_dump(exclude_unset=True))
    return _product_out(updated)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: str,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> None:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    CatalogService(db).delete(UUID(product_id))


@router.get("/products/{product_id}/aliases", response_model=list[AliasOut])
def list_aliases(
    product_id: str,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> list[AliasOut]:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    return [
        AliasOut(id=str(a.id), alias=a.alias, source=a.source or "manual")
        for a in CatalogService(db).list_aliases(UUID(product_id))
    ]


@router.post("/products/{product_id}/aliases", status_code=status.HTTP_201_CREATED)
def add_alias(
    product_id: str,
    body: AliasCreateRequest,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> AliasOut:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    alias_row = CatalogService(db).add_alias(user.id, UUID(product_id), body.alias, source="mini")
    return AliasOut(id=str(alias_row.id), alias=alias_row.alias, source=alias_row.source or "mini")


@router.get("/listings", response_model=list[CatalogListingOut])
def list_listings(
    catalog_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> list[CatalogListingOut]:
    cid = UUID(catalog_id) if catalog_id else None
    rows = CatalogService(db).list_listings(user.id, catalog_id=cid, status=status, limit=limit)
    return [_listing_out(r) for r in rows]


@router.post("/listings", response_model=CatalogListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(
    body: CatalogListingBody,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogListingOut:
    product = CatalogService(db).get_for_admin(UUID(body.catalog_id))
    if product.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    row = CatalogService(db).create_listing(
        user.id,
        UUID(body.catalog_id),
        **body.model_dump(exclude={"catalog_id"}),
    )
    return _listing_out(row)


@router.put("/listings/{listing_id}", response_model=CatalogListingOut)
def update_listing(
    listing_id: str,
    body: CatalogListingUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogListingOut:
    row = CatalogService(db).get_listing(UUID(listing_id))
    if row.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    updated = CatalogService(db).update_listing(UUID(listing_id), **body.model_dump(exclude_unset=True))
    return _listing_out(updated)


def _preview_out(hit, fields: dict) -> CatalogAnnouncementPreview:
    return CatalogAnnouncementPreview(
        found=True,
        message_id=str(hit.message_id),
        chat_id=str(hit.chat_id),
        chat_name=hit.chat_name,
        sent_at=hit.sent_at,
        title=hit.title,
        **fields,
    )


@router.get("/announcements", response_model=list[CatalogAnnouncementSummary])
def list_announcements(
    limit: int = Query(default=30, ge=1, le=80),
    lookback_hours: int = Query(default=168, ge=24, le=720),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> list[CatalogAnnouncementSummary]:
    rows = list_recent_announcements(db, user.id, lookback_hours=lookback_hours, limit=limit)
    out: list[CatalogAnnouncementSummary] = []
    for hit in rows:
        preview = (hit.content or "").replace("\n", " ")[:80]
        out.append(
            CatalogAnnouncementSummary(
                message_id=str(hit.message_id),
                chat_id=str(hit.chat_id),
                chat_name=hit.chat_name,
                title=hit.title,
                preview=preview,
                sent_at=hit.sent_at,
            )
        )
    return out


@router.get("/announcements/preview", response_model=CatalogAnnouncementPreview)
def preview_announcement(
    canonical_name: str = Query(default=""),
    message_id: str | None = Query(default=None),
    lookback_hours: int = Query(default=168, ge=24, le=720),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogAnnouncementPreview:
    mid = UUID(message_id) if message_id else None
    hit = find_announcement_for_product(
        db,
        user.id,
        canonical_name.strip(),
        lookback_hours=lookback_hours,
        message_id=mid,
    )
    if not hit:
        return CatalogAnnouncementPreview(found=False)
    fields = preview_product_fields(canonical_name.strip() or hit.title, hit.content)
    imgs = resolve_announcement_images(db, hit, fields.get("canonical_name") or canonical_name.strip() or hit.title)
    fields["cover_image"] = imgs.cover_image
    fields["images"] = imgs.images or []
    variant_rows = CatalogVariantService.preview_rows(hit.content, imgs.images or [])
    fields["variants"] = [CatalogVariantOut(**row) for row in variant_rows]
    return _preview_out(hit, fields)


@router.get("/products/{product_id}/variants", response_model=list[CatalogVariantOut])
def list_product_variants(
    product_id: str,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> list[CatalogVariantOut]:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    variants = CatalogVariantService(db).list_for_product(row.id)
    return [
        CatalogVariantOut(
            id=str(v.id),
            marker=v.marker or "",
            variant_name=v.variant_name,
            spec=v.spec or "",
            unit=v.unit or "份",
            unit_price=float(v.unit_price or 0),
            cover_image=v.cover_image or "",
            sort_order=int(v.sort_order or 0),
            enabled=bool(v.enabled),
        )
        for v in variants
    ]


@router.put("/products/{product_id}/variants", response_model=list[CatalogVariantOut])
def update_product_variants(
    product_id: str,
    body: CatalogVariantBatchUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> list[CatalogVariantOut]:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    updated = CatalogVariantService(db).update_manual(
        user.id,
        row.id,
        [item.model_dump(exclude_unset=True) for item in body.variants],
    )
    return [
        CatalogVariantOut(
            id=str(v.id),
            marker=v.marker or "",
            variant_name=v.variant_name,
            spec=v.spec or "",
            unit=v.unit or "份",
            unit_price=float(v.unit_price or 0),
            cover_image=v.cover_image or "",
            sort_order=int(v.sort_order or 0),
            enabled=bool(v.enabled),
        )
        for v in updated
    ]


def _sync_run_out(result) -> CatalogSyncRunResult:
    return CatalogSyncRunResult(
        scanned=result.scanned,
        matched=result.matched,
        products_created=result.products_created,
        products_updated=result.products_updated,
        products_unchanged=result.products_unchanged,
        listings_created=result.listings_created,
        aliases_added=result.aliases_added,
        skipped=result.skipped,
        errors=list(result.errors),
    )


@router.get("/sync-settings", response_model=CatalogSyncSettingsOut)
def get_sync_settings(
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogSyncSettingsOut:
    data = CatalogSyncSettingsService(db).get_settings(user.id)
    return CatalogSyncSettingsOut(**data)


@router.put("/sync-settings", response_model=CatalogSyncSettingsOut)
def update_sync_settings(
    body: CatalogSyncSettingsUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogSyncSettingsOut:
    svc = CatalogSyncSettingsService(db)
    was_enabled = svc.get_settings(user.id)["enabled"]
    data = svc.set_enabled(user.id, body.enabled)
    if body.enabled and not was_enabled:
        CatalogSyncService(db).process_recent_announcements(
            user_ids=[user.id],
            auto_sync_only=False,
            lookback_hours=72,
        )
        data = svc.get_settings(user.id)
    return CatalogSyncSettingsOut(**data)


@router.post("/sync/run", response_model=CatalogSyncRunResult)
def run_catalog_sync(
    lookback_hours: int = Query(default=72, ge=24, le=720),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> CatalogSyncRunResult:
    result = CatalogSyncService(db).process_recent_announcements(
        user_ids=[user.id],
        auto_sync_only=False,
        lookback_hours=lookback_hours,
    )
    return _sync_run_out(result)


@router.get("/sync/logs", response_model=list[CatalogSyncLogOut])
def list_sync_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> list[CatalogSyncLogOut]:
    rows = CatalogSyncSettingsService(db).list_logs(user.id, limit=limit, offset=offset)
    return [CatalogSyncLogOut(**row) for row in rows]
