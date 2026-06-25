"""尾部编号匹配（包子⑦）。"""

from __future__ import annotations

import uuid
from decimal import Decimal
from unittest.mock import MagicMock

from analyzer.product_match import match_product


def test_trailing_marker_via_db_variant():
    db = MagicMock()
    cat_id = uuid.uuid4()
    vid = uuid.uuid4()
    cat = MagicMock()
    cat.id = cat_id
    cat.enabled = True
    cat.canonical_name = "鲜肉包"
    cat.unit = "盒"
    cat.unit_price = Decimal("0")
    variant = MagicMock()
    variant.id = vid
    variant.marker = "⑦"
    variant.variant_name = "菠菜红豆花卷"
    variant.enabled = True
    variant.unit = "盒"
    variant.unit_price = Decimal("6")

    def execute_side_effect(stmt):
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        result.first.return_value = None
        result.scalars.return_value = iter([])
        result.all.return_value = [(variant, cat)]
        return result

    db.execute.side_effect = execute_side_effect
    db.get.return_value = cat

    hit = match_product(db, uuid.uuid4(), "包子⑦")
    assert hit is not None
    assert hit.catalog_variant_id == vid
    assert hit.variant_name == "菠菜红豆花卷"
    assert hit.canonical_name == "鲜肉包"


def test_plain_product_name_does_not_crash():
    """无编号品名不应误走 marker 分支。"""
    db = MagicMock()
    db.execute.return_value.scalar_one_or_none.return_value = None
    db.execute.return_value.first.return_value = None
    db.execute.return_value.scalars.return_value = iter([])
    db.execute.return_value.all.return_value = []
    assert match_product(db, uuid.uuid4(), "酱肉包") is None
