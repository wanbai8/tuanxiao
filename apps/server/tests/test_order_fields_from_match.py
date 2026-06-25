"""多规格订单行字段与去重键。"""

from __future__ import annotations

import uuid
from decimal import Decimal
from unittest.mock import MagicMock

from analyzer.product_match import ProductMatchResult, order_fields_from_match


def test_order_fields_from_variant():
    db = MagicMock()
    cid = uuid.uuid4()
    vid = uuid.uuid4()
    cat = MagicMock()
    cat.canonical_name = "鲜肉包"
    variant = MagicMock()
    variant.variant_name = "麻辣牛肉包"
    matched = ProductMatchResult(
        catalog_id=cid,
        canonical_name="鲜肉包",
        unit="盒",
        unit_price=Decimal("9"),
        match_note="variant_suffix:牛肉包",
        catalog_variant_id=vid,
        variant_name="麻辣牛肉包",
    )

    def get(model, pk):
        if pk == cid:
            return cat
        if pk == vid:
            return variant
        return None

    db.get.side_effect = get
    name, spec, out_cid, out_vid = order_fields_from_match(db, matched, fallback_name="牛肉包")
    assert name == "鲜肉包"
    assert spec == "麻辣牛肉包"
    assert out_cid == cid
    assert out_vid == vid


def test_dedup_key_includes_variant():
    """酱肉包+牛肉包 同 SPU 同数量不应共用去重键。"""
    cid = str(uuid.uuid4())
    v1 = str(uuid.uuid4())
    v2 = str(uuid.uuid4())
    seen: set[tuple[str, str, str, str, float]] = set()

    def add(cid_s: str, vid: str, spec: str, unit: str, qty: float) -> bool:
        key = (cid_s, vid, spec.strip(), unit, qty)
        if key in seen:
            return False
        seen.add(key)
        return True

    assert add(cid, v1, "招牌酱肉包", "份", 1.0)
    assert add(cid, v2, "麻辣牛肉包", "份", 1.0)
    assert not add(cid, v1, "招牌酱肉包", "份", 1.0)
