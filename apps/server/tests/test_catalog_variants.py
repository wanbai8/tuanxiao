"""编号规格解析测试。"""

from shared.integrations.catalog_variants import (
    parse_variant_index_from_announcement,
    resolve_variant_product_name,
    split_base_and_marker,
)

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
