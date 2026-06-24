"""小程序团长端 — 产品库与发布。"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from api.deps import get_current_leader, get_database
from shared.models.product_catalog import CatalogListing, ProductCatalog
from shared.models.user import User
from shared.schemas.catalog import (
    AliasCreateRequest,
    CatalogListingBody,
    CatalogListingOut,
    CatalogListingUpdate,
    CatalogProductBody,
    CatalogProductOut,
    CatalogProductUpdate,
)
from shared.services.catalog_service import CatalogService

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


@router.post("/products/{product_id}/aliases", status_code=status.HTTP_201_CREATED)
def add_alias(
    product_id: str,
    body: AliasCreateRequest,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> dict:
    row = CatalogService(db).get_for_admin(UUID(product_id))
    if row.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问")
    alias_row = CatalogService(db).add_alias(user.id, UUID(product_id), body.alias, source="mini")
    return {"id": str(alias_row.id), "alias": alias_row.alias}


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
