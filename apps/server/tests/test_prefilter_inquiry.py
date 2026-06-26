"""询价/闲聊不应解析为订单行。"""

from analyzer.prefilter import is_plausible_order_line, should_analyze_with_llm
from analyzer.rules import looks_like_order, parse_order_text


def test_inquiry_fish_extra():
    raw = "鱼给有多余的？我要"
    assert not looks_like_order(raw)
    assert not should_analyze_with_llm(raw)
    assert parse_order_text(raw, "x") == []
    assert not is_plausible_order_line(raw, 1, raw)


def test_normal_order_still_ok():
    raw = "梅子小排1份"
    assert looks_like_order(raw)
    assert should_analyze_with_llm(raw)
    drafts = parse_order_text(raw, "x")
    assert len(drafts) == 1
    assert is_plausible_order_line(drafts[0].product_name, drafts[0].quantity, raw)
