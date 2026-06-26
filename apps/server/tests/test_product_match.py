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
    assert units_compatible("份", "个")
    assert units_compatible("个", "盒")
    assert units_compatible("份", "瓶")
    assert units_compatible("份", "袋")
    assert units_compatible("份", "份")
    assert not units_compatible("份", "斤")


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


def test_assess_one_fen_skips_unit_mismatch_for_catalog_unit():
    db = MagicMock()
    cat_id = uuid.uuid4()
    cat = MagicMock()
    cat.id = cat_id
    cat.enabled = True
    cat.canonical_name = "虾肉馄饨"
    cat.unit = "袋"
    cat.unit_price = Decimal("10")

    def execute_side_effect(stmt):
        result = MagicMock()
        result.scalar_one_or_none.return_value = cat
        result.first.return_value = None
        result.scalars.return_value = iter([])
        result.all.return_value = []
        return result

    db.execute.side_effect = execute_side_effect
    db.get.return_value = cat

    out = assess_catalog_match(db, uuid.uuid4(), "虾肉馄饨", "份", order_qty=1)
    assert not out.needs_review
    assert out.matched is not None

    out2 = assess_catalog_match(db, uuid.uuid4(), "虾肉馄饨", "份", order_qty=2)
    assert not out2.needs_review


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
    assert out.reason and "unit_mismatch" in out.reason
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


def test_parser_rule_jiangroubao_gets_variant():
    from sqlalchemy import select

    from shared.db.session import get_session_factory
    from shared.models.user import User
    from shared.services.subscription_service import SubscriptionService

    db = get_session_factory()()
    user = next(u for u in db.execute(select(User)).scalars() if SubscriptionService(db).list_for_user(u.id))
    if user is None:
        return
    from analyzer.product_match import assess_catalog_match, order_fields_from_match

    out = assess_catalog_match(db, user.id, "酱肉包", "份")
    assert out.matched is not None
    assert not out.needs_review
    assert out.matched.catalog_variant_id is not None
    name, spec, _, vid = order_fields_from_match(db, out.matched, fallback_name="酱肉包")
    assert name == "世馨破酥包"
    assert spec == "招牌酱肉包"
    assert vid is not None
    out2 = assess_catalog_match(db, user.id, "凤梨", "份")
    assert out2.matched is not None
    assert not out2.needs_review
    assert "树上熟凤梨" in out2.matched.canonical_name
    out3 = assess_catalog_match(db, user.id, "凤梨", "个")
    assert out3.matched is not None
    assert not out3.needs_review
    db.close()


def test_parse_jiangrou_and_fengli():
    from analyzer.rules import parse_order_text

    raw = "@土特产店-小毛 一份酱肉包，一份凤梨"
    drafts = parse_order_text(raw, "吕蘅")
    assert len(drafts) == 2
    names = {d.product_name for d in drafts}
    assert names == {"酱肉包", "凤梨"}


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
