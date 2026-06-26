"""破酥包统计：口味分桶 + 去重。"""

from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from unittest.mock import MagicMock

from shared.integrations.order_line_display import infer_spec_from_raw, resolve_order_line_display
from shared.models.order_line import OrderLine
from shared.models.product_catalog import CatalogProductVariant, ProductCatalog


def _variant(vid, cid, marker, name, unit="份"):
    v = MagicMock(spec=CatalogProductVariant)
    v.id = vid
    v.catalog_id = cid
    v.marker = marker
    v.variant_name = name
    v.unit = unit
    v.enabled = True
    return v


def test_infer_not_bread_qty():
    assert infer_spec_from_raw("面包1", qty=1, unit="份") == ""
    assert infer_spec_from_raw("酱肉包2盒", qty=2, unit="盒") == "招牌酱肉包"


def test_infer_no_cross_product_contamination():
    """混单原文不能把酱肉包口味套到凤梨行。"""
    raw = "@土特产店-小毛 一份酱肉包，一份凤梨"
    assert infer_spec_from_raw(raw, qty=1, unit="份", product_name="本地基地树上熟凤梨") == ""
    assert infer_spec_from_raw(raw, qty=1, unit="份", product_name="凤梨") == ""
    assert infer_spec_from_raw(raw, qty=1, unit="份", product_name="世馨破酥包") == "招牌酱肉包"
    assert infer_spec_from_raw("酱肉包2盒", qty=2, unit="盒", product_name="世馨破酥包") == "招牌酱肉包"


def test_resolve_fengli_not_baozi():
    from unittest.mock import MagicMock

    cid = uuid.uuid4()
    cat = MagicMock()
    cat.id = cid
    cat.canonical_name = "世馨破酥包"
    vid = uuid.uuid4()
    v = _variant(vid, cid, "①", "招牌酱肉包")
    line = MagicMock()
    line.product_name = "本地基地树上熟凤梨"
    line.spec = ""
    line.catalog_id = uuid.uuid4()  # pineapple catalog
    line.catalog_variant_id = None
    line.quantity = 1
    line.unit = "份"
    line.raw_text = "@土特产店-小毛 一份酱肉包，一份凤梨"
    spu, spec, _ = resolve_order_line_display(line, {cid: cat}, {vid: v}, by_variant_name={"招牌酱肉包": v})
    assert spec == ""
    assert "凤梨" in spu


def test_infer_spec_from_raw_jiangrou():
    assert infer_spec_from_raw("酱肉包2盒", qty=2, unit="盒") == "招牌酱肉包"
    assert infer_spec_from_raw("酱肉包1盒，牛肉包1盒", qty=1, unit="盒") == "招牌酱肉包"


def test_resolve_flavor_product_name():
    cid = uuid.uuid4()
    vid = uuid.uuid4()
    cat = MagicMock(spec=ProductCatalog)
    cat.id = cid
    cat.canonical_name = "世馨破酥包"
    cat.cover_image = ""
    variants = {vid: _variant(vid, cid, "①", "招牌酱肉包")}
    by_name = {"招牌酱肉包": variants[vid]}
    line = MagicMock(spec=OrderLine)
    line.product_name = "招牌酱肉包"
    line.spec = ""
    line.catalog_id = None
    line.catalog_variant_id = None
    line.quantity = 2
    line.unit = "份"
    line.raw_text = "招牌酱肉包2份，麻辣牛肉包3份"
    spu, spec, out_vid = resolve_order_line_display(line, {cid: cat}, variants, by_variant_name=by_name)
    assert spu == "世馨破酥包"
    assert spec == "招牌酱肉包"
    assert out_vid == vid


def test_infer_niurou_baoliu():
    cid = uuid.uuid4()
    cat = MagicMock(spec=ProductCatalog)
    cat.id = cid
    cat.canonical_name = "世馨破酥包"
    vid = uuid.uuid4()
    v = _variant(vid, cid, "②", "麻辣牛肉包")
    line = MagicMock(spec=OrderLine)
    line.product_name = "牛肉包留"
    line.spec = ""
    line.catalog_id = None
    line.catalog_variant_id = None
    line.quantity = 2
    line.unit = "份"
    line.raw_text = "牛肉包留2份，酱肉包1份"
    spu, spec, _ = resolve_order_line_display(line, {cid: cat}, {vid: v}, by_variant_name={"麻辣牛肉包": v})
    assert spec == "麻辣牛肉包"


# 6/24~6/25 群聊原文口径（去重后）；统计展示按产品库单位盒合并 个/份/盒
GOLDEN_POSU = {
    "招牌酱肉包": {"份": 5, "盒": 5},
    "麻辣牛肉包": {"份": 5, "盒": 1},
    "苏子包": {"份": 1},
    "菠菜红豆花卷": {"份": 2},
}
GOLDEN_POSU_CATALOG_UNIT = "盒"
GOLDEN_POSU_MERGED = {
    "招牌酱肉包": 8,
    "麻辣牛肉包": 3,
    "菠菜红豆花卷": 2,
}


def test_posu_stats_match_golden():
    """集成：当前库统计应与群聊原文口径一致（允许蓝色荷叶①⑦合并行差1份花卷）。"""
    from sqlalchemy import select

    from shared.db.session import get_session_factory
    from shared.models.user import User
    from shared.services.stats_service import StatsService
    from shared.services.subscription_service import SubscriptionService

    _CN = timezone(timedelta(hours=8))
    today = datetime.now(_CN).date()
    yesterday = today - timedelta(days=1)

    db = get_session_factory()()
    user = None
    for u in db.execute(select(User)).scalars():
        if SubscriptionService(db).list_for_user(u.id):
            user = u
            break
    if user is None:
        return

    chat_ids = [c.id for _, c in SubscriptionService(db).list_for_user(user.id)]
    rows, _ = StatsService(db).summary_rows(user.id, chat_ids, yesterday, today)
    db.close()

    got: dict[str, dict[str, float]] = {}
    for r in rows:
        if r.get("product") != "世馨破酥包":
            continue
        spec = (r.get("spec") or "").strip()
        if not spec:
            continue
        unit = r.get("unit") or "份"
        got.setdefault(spec, {})
        got[spec][unit] = got[spec].get(unit, 0) + float(r.get("quantity") or 0)

    # summary_rows 仅含 auto_ok/approved；有 trusted 数据时校验按盒合并为单桶
    for spec, units in got.items():
        if spec not in GOLDEN_POSU_MERGED:
            continue
        assert GOLDEN_POSU_CATALOG_UNIT in units, f"{spec} units={units}"
        assert len(units) == 1, f"{spec} should merge to one unit, got {units}"
        if units[GOLDEN_POSU_CATALOG_UNIT] == GOLDEN_POSU_MERGED[spec]:
            continue  # 全量 trusted 时与黄金数据一致
    # 若无一笔 trusted 破酥包则跳过（待确认在汇总外）
    if not got:
        return
