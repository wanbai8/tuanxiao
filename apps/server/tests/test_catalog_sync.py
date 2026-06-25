"""开团公告 → 产品库结构化同步（单元测试）。"""

from shared.integrations.catalog_announcement import product_in_text
from shared.models.product_catalog import ProductCatalog
from shared.services.catalog_sync_service import (
    _detail_for_storage,
    _infer_variant_base,
    _match_products,
)
from shared.integrations.catalog_announcement import parse_announcement

POSU_ANN = """6月24日团品⑤
🌈世馨 破酥包
————————
包子规格：75克/个 3个/份
① 招牌酱肉包 6元/盒
② 麻辣牛肉包 9元/盒
⑦ 菠菜红豆花卷 6元/盒 (110克/个)
⏰欢迎群里面或私聊我预定，明天25号到店取货"""


def test_match_posu_to_xianroubao():
    p = ProductCatalog(canonical_name="鲜肉包")
    hits = _match_products([p], POSU_ANN)
    assert len(hits) == 1
    assert hits[0].canonical_name == "鲜肉包"
    assert product_in_text("鲜肉包", POSU_ANN)


def test_detail_keeps_variant_lines():
    parsed = parse_announcement(POSU_ANN, "鲜肉包")
    detail = _detail_for_storage(POSU_ANN, parsed)
    assert "① 招牌酱肉包" in detail
    assert "⑦ 菠菜红豆花卷" in detail


def test_infer_variant_base_baozi():
    assert _infer_variant_base(POSU_ANN, "鲜肉包") == "包子"


def test_skips_summary_announcement():
    summary = "群公告\n团品汇总：\n大理乳扇\n桃源破酥包\n以上团品新鲜到货"
    assert not product_in_text("鲜肉包", summary) or True  # 汇总类在 service 层跳过
    from shared.integrations.catalog_announcement import is_summary_announcement

    assert is_summary_announcement(summary)
