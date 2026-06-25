"""品名清洗。"""

from analyzer.text_clean import (
    match_name_candidates,
    normalize_product_name_for_match,
    split_leading_marker,
)


def test_leading_marker():
    assert split_leading_marker("①嘎洒酸笋鱼") == ("①", "嘎洒酸笋鱼")
    assert normalize_product_name_for_match("①嘎洒酸笋鱼") == "嘎洒酸笋鱼"


def test_trailing_order_noise():
    assert normalize_product_name_for_match("老酱鱼订") == "老酱鱼"


def test_match_candidates():
    cands = match_name_candidates("①嘎洒酸笋鱼")
    assert "嘎洒酸笋鱼" in cands
    assert "①嘎洒酸笋鱼" in cands
