"""产品库 diff 比对测试。"""

from decimal import Decimal

from shared.integrations.catalog_product_diff import DesiredProductState, diff_product
from shared.integrations.catalog_variants import ParsedVariantRow
from shared.models.product_catalog import CatalogProductVariant, ProductCatalog


def test_diff_consistent_product():
    product = ProductCatalog(
        canonical_name="鲜肉包",
        spec="75克/个 3个/份",
        unit="盒",
        unit_price=Decimal("6"),
        detail="same",
        cover_image="https://img/a.jpg",
        images=["https://img/a.jpg"],
    )
    desired = DesiredProductState(
        spec="75克/个 3个/份",
        unit="盒",
        unit_price=6.0,
        detail="same",
        cover_image="https://img/a.jpg",
        images=["https://img/a.jpg"],
    )
    assert diff_product(product, [], desired).is_consistent


def test_diff_detects_price_change():
    product = ProductCatalog(
        canonical_name="鲜肉包",
        unit_price=Decimal("6"),
        unit="盒",
    )
    desired = DesiredProductState(unit="盒", unit_price=9.0)
    diff = diff_product(product, [], desired)
    assert not diff.is_consistent
    assert "unit_price" in diff.changed_fields


def test_diff_detects_variant_change():
    product = ProductCatalog(canonical_name="鲜肉包")
    variants = [
        CatalogProductVariant(marker="①", variant_name="招牌酱肉包", unit="盒", unit_price=Decimal("6")),
    ]
    desired = DesiredProductState(
        variant_rows=[
            ParsedVariantRow(marker="①", variant_name="招牌酱肉包", spec="", unit="盒", unit_price=6.0),
            ParsedVariantRow(marker="②", variant_name="麻辣牛肉包", spec="", unit="盒", unit_price=9.0),
        ]
    )
    diff = diff_product(product, variants, desired)
    assert not diff.is_consistent
    assert "variants" in diff.changed_fields
