"""产品库品名/单位比对。"""

from __future__ import annotations

import uuid
from decimal import Decimal
from unittest.mock import MagicMock

from analyzer.product_match import (
    assess_catalog_match,
    units_compatible,
)
from analyzer.trust import REVIEW_AUTO_OK, REVIEW_PENDING


def test_units_compatible_weight():
    assert units_compatible("斤", "公斤")
    assert units_compatible("公斤", "千克")
    assert not units_compatible("份", "个")
    assert units_compatible("份", "份")


def test_assess_unknown_product():
    db = MagicMock()
    db.execute.return_value.scalar_one_or_none.return_value = None
    db.execute.return_value.first.return_value = None
    db.execute.return_value.scalars.return_value = iter([])
    uid = uuid.uuid4()
    out = assess_catalog_match(db, uid, "不存在的产品", "份")
    assert out.matched is None
    assert out.needs_review
    assert out.reason == "unknown_product"


def test_units_compatible_fen_generic():
    assert units_compatible("份", "盒")
    assert units_compatible("份", "个")
    assert not units_compatible("份", "斤")


def test_assess_unit_mismatch_weight_only():
    db = MagicMock()
    cat_id = uuid.uuid4()
    cat = MagicMock()
    cat.id = cat_id
    cat.enabled = True
    cat.canonical_name = "牛油果"
    cat.unit = "个"
    cat.unit_price = Decimal("5")

    def execute_side_effect(stmt):
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        result.first.return_value = None
        result.scalars.return_value = iter([cat])
        return result

    db.execute.side_effect = execute_side_effect
    db.get.return_value = cat

    out = assess_catalog_match(db, uuid.uuid4(), "牛油果", "斤")
    assert out.needs_review
    assert out.reason == "unit_mismatch"
    assert out.matched is not None
    assert out.matched.catalog_id == cat_id


def test_assess_suffix_alias():
    from unittest.mock import MagicMock

    db = MagicMock()
    cat_id = uuid.uuid4()
    cat = MagicMock()
    cat.id = cat_id
    cat.enabled = True
    cat.canonical_name = "嘎洒酸笋鱼"
    cat.unit = "份"
    cat.unit_price = Decimal("0")
    alias = MagicMock()
    alias.alias = "老酱鱼"
    alias.catalog_variant_id = None

    def execute_side_effect(stmt):
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        result.first.return_value = None
        result.scalars.return_value = iter([])
        result.all.return_value = [(alias, cat)]
        return result

    db.execute.side_effect = execute_side_effect
    db.get.return_value = cat

    out = assess_catalog_match(db, uuid.uuid4(), "观音山老酱鱼", "份")
    assert not out.needs_review
    assert out.matched is not None
    assert out.matched.catalog_id == cat_id
    assert "alias_suffix" in (out.matched.match_note or "")


def test_variant_suffix_name():
    from unittest.mock import MagicMock

    from analyzer.product_match import _match_variant_suffix

    db = MagicMock()
    cat = MagicMock()
    cat.enabled = True
    variant = MagicMock()
    variant.variant_name = "麻辣牛肉包"
    variant.enabled = True
    db.execute.return_value.all.return_value = [(variant, cat)]
    hit = _match_variant_suffix(db, uuid.uuid4(), "牛肉包")
    assert hit is not None
    assert hit[0].variant_name == "麻辣牛肉包"


def test_assess_exact_match_ok():
    db = MagicMock()
    cat_id = uuid.uuid4()
    cat = MagicMock()
    cat.id = cat_id
    cat.enabled = True
    cat.canonical_name = "牛油果"
    cat.unit = "个"
    cat.unit_price = Decimal("5")

    def execute_side_effect(stmt):
        result = MagicMock()
        # parser rule miss
        result.scalar_one_or_none.return_value = cat
        result.first.return_value = None
        result.scalars.return_value = iter([])
        return result

    db.execute.side_effect = execute_side_effect
    db.get.return_value = cat

    out = assess_catalog_match(db, uuid.uuid4(), "牛油果", "个")
    assert not out.needs_review
    assert out.matched is not None
    assert out.matched.review_status == REVIEW_AUTO_OK
