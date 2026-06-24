from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.product_catalog import CatalogListing, ProductCatalog
from shared.models.user import User
from shared.schemas.catalog import (
    AliasCreateRequest,
    CatalogListingCreate,
    CatalogListingOut,
    CatalogListingUpdate,
    CatalogProductCreate,
    CatalogProductOut,
    CatalogProductUpdate,
)
from shared.services.catalog_service import CatalogService

router = APIRouter(prefix="/catalog", tags=["admin-catalog"])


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
    user_id: str,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> list[CatalogProductOut]:
    rows = CatalogService(db).list_for_user(UUID(user_id))
    return [_product_out(r) for r in rows]


@router.post("/products", response_model=CatalogProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    body: CatalogProductCreate,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> CatalogProductOut:
    row = CatalogService(db).create(UUID(body.user_id), **body.model_dump(exclude={"user_id"}))
    return _product_out(row)


@router.put("/products/{product_id}", response_model=CatalogProductOut)
def update_product(
    product_id: str,
    body: CatalogProductUpdate,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> CatalogProductOut:
    row = CatalogService(db).update(UUID(product_id), **body.model_dump(exclude_unset=True))
    return _product_out(row)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: str,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> None:
    CatalogService(db).delete(UUID(product_id))


@router.post("/products/{product_id}/aliases", status_code=status.HTTP_201_CREATED)
def add_alias(
    product_id: str,
    body: AliasCreateRequest,
    user_id: str,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> dict:
    CatalogService(db).get_for_admin(UUID(product_id))
    row = CatalogService(db).add_alias(UUID(user_id), UUID(product_id), body.alias, source="manual")
    return {"id": str(row.id), "alias": row.alias}


@router.get("/listings", response_model=list[CatalogListingOut])
def list_listings(
    user_id: str,
    catalog_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> list[CatalogListingOut]:
    cid = UUID(catalog_id) if catalog_id else None
    rows = CatalogService(db).list_listings(UUID(user_id), catalog_id=cid, status=status, limit=limit)
    return [_listing_out(r) for r in rows]


@router.post("/listings", response_model=CatalogListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(
    body: CatalogListingCreate,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> CatalogListingOut:
    row = CatalogService(db).create_listing(
        UUID(body.user_id),
        UUID(body.catalog_id),
        **body.model_dump(exclude={"user_id", "catalog_id"}),
    )
    return _listing_out(row)


@router.put("/listings/{listing_id}", response_model=CatalogListingOut)
def update_listing(
    listing_id: str,
    body: CatalogListingUpdate,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> CatalogListingOut:
    row = CatalogService(db).update_listing(UUID(listing_id), **body.model_dump(exclude_unset=True))
    return _listing_out(row)


@router.get("/listings/{listing_id}", response_model=CatalogListingOut)
def get_listing(
    listing_id: str,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> CatalogListingOut:
    return _listing_out(CatalogService(db).get_listing(UUID(listing_id)))
