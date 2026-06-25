"""规格解析测试。"""

from shared.integrations.catalog_announcement import _extract_spec, parse_announcement

POSU = """6月24日团品⑤
🌈世馨 破酥包
包子规格：75克/个  3个/份
①招牌酱肉包  6元/盒
⑥玫瑰花卷 6元/盒 （110克/个）
⑦菠菜红豆花卷 6元/盒（110克/个）
⏰欢迎预定"""


def test_extract_baozi_spec():
    spec = _extract_spec(POSU)
    assert "75克/个" in spec
    assert "3个/份" in spec
    assert "⑥玫瑰花卷：110克/个" in spec
    assert "⑦菠菜红豆花卷：110克/个" in spec
    assert "克/个个" not in spec


def test_parse_announcement_spec_and_unit():
    p = parse_announcement(POSU, "鲜肉包")
    assert p.unit == "盒"
    assert p.unit_price == 6.0
    assert "75克/个" in p.spec
