"""规则解析单元测试。"""

from analyzer.rules import is_rules_incomplete, looks_like_order, parse_order_text
from analyzer.syntax import normalize_units


def test_normalize_kg():
    assert normalize_units("紫洋芋5kg") == "紫洋芋5公斤"
    assert normalize_units("紫洋芋1KG") == "紫洋芋1公斤"


def test_parse_kg_orders():
    for raw, qty, unit in [
        ("紫洋芋5kg", 5, "公斤"),
        ("紫洋芋1kg", 1, "公斤"),
        ("紫洋芋3斤", 3, "斤"),
        ("紫洋芋2公斤", 2, "公斤"),
    ]:
        assert looks_like_order(raw), raw
        drafts = parse_order_text(raw, "买家")
        assert len(drafts) == 1, raw
        assert drafts[0].product_name == "紫洋芋"
        assert drafts[0].quantity == qty
        assert drafts[0].unit == unit


def test_kg_order_hint():
    """修复前：ORDER_HINT 不匹配 5kg，但 looks_like 为真、parse 为空。"""
    assert parse_order_text("紫洋芋5kg", "x"), "kg 必须能解析出订单行"


def test_strip_at_in_product_name():
    from analyzer.text_clean import strip_at_mentions

    assert strip_at_mentions("@②土特产店-小毛 泡鲁达") == "泡鲁达"


def test_parse_at_mention_order():
    raw = "@②土特产店-小毛 泡鲁达2份"
    drafts = parse_order_text(raw, "夏沙")
    assert len(drafts) == 1
    assert drafts[0].product_name == "泡鲁达"
    assert drafts[0].quantity == 2
    assert drafts[0].unit == "份"


def test_parse_ge_shared_qty_with_variant_suffix():
    """包子①、⑦各一份 → 两行，⑦ 须展开为包子⑦（否则会被 prefilter 丢弃）。"""
    raw = "包子①、⑦各一份"
    drafts = parse_order_text(raw, "蓝色荷叶")
    assert len(drafts) == 2
    by_name = {d.product_name: d for d in drafts}
    assert by_name["包子①"].quantity == 1
    assert by_name["包子⑦"].quantity == 1
    assert by_name["包子①"].unit == "份"
    assert not is_rules_incomplete(raw, drafts)


def test_parse_ge_arabic_variant_suffix():
    drafts = parse_order_text("酱肉包1、3各2份", "x")
    assert len(drafts) == 2
    names = {d.product_name for d in drafts}
    assert "酱肉包1" in names
    assert "酱肉包3" in names
    assert all(d.quantity == 2 for d in drafts)


def test_parse_space_separated_multi_item():
    raw = "芒果2斤 菠萝饭两个"
    drafts = parse_order_text(raw, "x")
    assert len(drafts) == 2
    by_name = {d.product_name: d for d in drafts}
    assert by_name["芒果"].quantity == 2
    assert by_name["芒果"].unit == "斤"
    assert by_name["菠萝饭"].quantity == 2
    assert by_name["菠萝饭"].unit == "个"
    assert not is_rules_incomplete(raw, drafts)
    raw = "@小丸子 给我二两肥肠，一瓶木瓜炖奶"
    drafts = parse_order_text(raw, "小丸子")
    assert len(drafts) == 2
    by_name = {d.product_name: d for d in drafts}
    assert by_name["肥肠"].quantity == 2
    assert by_name["肥肠"].unit == "两"
    assert by_name["木瓜炖奶"].quantity == 1
    assert by_name["木瓜炖奶"].unit == "瓶"
    assert not is_rules_incomplete(raw, drafts)


def test_parse_comma_mixed_meizi_fengli():
    raw = "梅子小排1份，凤梨2个"
    drafts = parse_order_text(raw, "子自知")
    assert len(drafts) == 2
    by_name = {d.product_name: d for d in drafts}
    assert by_name["梅子小排"].quantity == 1
    assert by_name["梅子小排"].unit == "份"
    assert by_name["凤梨"].quantity == 2
    assert by_name["凤梨"].unit == "个"
    assert not is_rules_incomplete(raw, drafts)


def test_parse_dunhao_separated_multi_item():
    """馒头一份、虾肉馄饨一盒 — 顿号各段自带数量，不能整段只匹配末尾一盒。"""
    raw = "馒头一份、虾肉馄饨一盒"
    drafts = parse_order_text(raw, "心琴")
    assert len(drafts) == 2
    by_name = {d.product_name: d for d in drafts}
    assert by_name["馒头"].quantity == 1
    assert by_name["馒头"].unit == "份"
    assert by_name["虾肉馄饨"].quantity == 1
    assert by_name["虾肉馄饨"].unit == "盒"
    assert not is_rules_incomplete(raw, drafts)


def test_parse_milk_bottle_auto_ok():
    drafts = parse_order_text("牛奶一瓶", "君洋")
    assert len(drafts) == 1
    assert drafts[0].product_name == "牛奶"
    assert drafts[0].quantity == 1
    assert drafts[0].unit == "瓶"
    assert not drafts[0].needs_review
    assert drafts[0].confidence >= 0.85


def test_parse_dunhao_ge_shared_qty_unchanged():
    """包子①、⑦各一份 — 含「各」仍走分摊，不按顿号硬拆。"""
    raw = "包子①、⑦各一份"
    drafts = parse_order_text(raw, "x")
    assert len(drafts) == 2
    assert {d.product_name for d in drafts} == {"包子①", "包子⑦"}


def test_normalize_l_typo_before_unit():
    assert normalize_units("老醬鱼l份") == "老醬鱼1份"
    raw = "梅子小排1份  老醬鱼l份"
    drafts = parse_order_text(raw, "x")
    assert len(drafts) == 2
    assert {d.product_name for d in drafts} == {"梅子小排", "老醬鱼"}
