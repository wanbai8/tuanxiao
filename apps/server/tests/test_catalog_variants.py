"""编号规格解析测试。"""

from shared.integrations.catalog_variants import (
    parse_variant_index_from_announcement,
    parse_variant_rows_from_announcement,
    resolve_variant_product_name,
    split_base_and_marker,
)

POSU = """6月24日团品⑤
🌈世馨 破酥包
包子规格：75克/个  3个/份
①招牌酱肉包  6元/盒
⑥玫瑰花卷 6元/盒 （110克/个）
⑦菠菜红豆花卷 6元/盒（110克/个）
⏰欢迎预定"""

CHICKEN_FEET_ANNOUNCE = """周五美食来喽～
①凉拌藕片:.元/两
②木姜子鸡脚:.元/两
③蒜蓉虎皮鸡脚:元/两
④胡辣子鸡脚.元/两
⑤蒜香小米辣卤猪脚元/两
⑥五香卤猪脚元/两
"""


def test_parse_variant_index_from_announcement():
    m = parse_variant_index_from_announcement(CHICKEN_FEET_ANNOUNCE)
    assert m["③"] == "蒜蓉虎皮鸡脚"
    assert m["②"] == "木姜子鸡脚"
    assert m["①"] == "凉拌藕片"


def test_resolve_variant_product_name():
    m = parse_variant_index_from_announcement(CHICKEN_FEET_ANNOUNCE)
    assert resolve_variant_product_name("鸡脚③", m, base_hint="鸡脚") == "蒜蓉虎皮鸡脚"
    assert resolve_variant_product_name("③", m) == "蒜蓉虎皮鸡脚"


def test_split_base_and_marker():
    assert split_base_and_marker("包子⑦") == ("包子", "⑦")
    assert split_base_and_marker("⑦")[1] == "⑦"
    assert split_base_and_marker("酱肉包") == ("", "")


def test_parse_variant_rows_from_announcement():
    rows = parse_variant_rows_from_announcement(POSU, default_spec="75克/个 3个/份")
    assert len(rows) >= 3
    by_marker = {r.marker: r for r in rows}
    assert by_marker["①"].variant_name == "招牌酱肉包"
    assert by_marker["①"].unit == "盒"
    assert by_marker["①"].unit_price == 6.0
    assert "75克/个" in by_marker["①"].spec
    assert by_marker["⑥"].variant_name == "玫瑰花卷"
    assert "110克/个" in by_marker["⑥"].spec


def test_parse_variant_rows_includes_loose_price_lines():
    """无价/残缺价行也应建 SKU（与订单侧 parse_variant_index 对齐）。"""
    rows = parse_variant_rows_from_announcement(CHICKEN_FEET_ANNOUNCE)
    by_marker = {r.marker: r for r in rows}
    assert by_marker["③"].variant_name == "蒜蓉虎皮鸡脚"
    assert by_marker["③"].unit_price == 0.0


def test_select_primary_listing_prefers_base_hint():
    from shared.integrations.catalog_variants import _select_primary_listing
    from shared.models.product_catalog import CatalogListing

    baozi = CatalogListing(announcement=POSU)
    jijiao = CatalogListing(
        announcement="周五美食\n①凉拌藕片\n②木姜子鸡脚",
    )
    picked = _select_primary_listing([jijiao, baozi], "包子")
    assert picked is baozi


def test_order_variant_resolution_cases():
    """包子①、⑦ 等多编号场景。"""
    m = parse_variant_index_from_announcement(
        """①招牌酱肉包 6元/盒
②麻辣牛肉包 9元/盒
⑦菠菜红豆花卷 6元/盒"""
    )
    assert resolve_variant_product_name("包子①", m, base_hint="包子") == "招牌酱肉包"
    assert resolve_variant_product_name("包子⑦", m, base_hint="包子") == "菠菜红豆花卷"
    assert resolve_variant_product_name("⑦", m) == "菠菜红豆花卷"
