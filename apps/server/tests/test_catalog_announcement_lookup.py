"""开团公告查找测试。"""

from shared.integrations.catalog_announcement import product_in_text
from shared.services.catalog_announcement_lookup import preview_product_fields

POSU = """6月24日团品⑤
🌈世馨 破酥包
① 招牌酱肉包 6元/盒
⑦ 菠菜红豆花卷 6元/盒"""


def test_preview_product_fields_keeps_variants():
    fields = preview_product_fields("鲜肉包", POSU)
    assert fields["canonical_name"] == "鲜肉包"
    assert "① 招牌酱肉包" in fields["detail"]
    assert fields["unit_price"] == 6.0
    assert product_in_text("鲜肉包", POSU)


def test_preview_uses_title_when_no_name():
    fields = preview_product_fields("", POSU)
    assert "世馨" in fields["canonical_name"] or "破酥" in fields["canonical_name"]
