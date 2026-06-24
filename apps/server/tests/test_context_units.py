"""上下文补全单元测试。"""

from analyzer.context import (
    extract_reply_quote,
    is_quantity_only_text,
    is_verb_only_product,
)
from analyzer.rules import parse_order_text


def test_verb_only_product():
    assert is_verb_only_product("给我来")
    assert is_verb_only_product("给我")
    assert not is_verb_only_product("肥肠")


def test_quantity_only_text():
    assert is_quantity_only_text("给我来两公斤")
    assert is_quantity_only_text("我要一斤")
    assert not is_quantity_only_text("苹果一斤")


def test_quantity_only_does_not_parse_verb_as_product():
    assert parse_order_text("给我来两公斤", "x") == []


def test_reply_quote_extract():
    raw = "↳ 回复 团长: 山竹1公斤 团购价12"
    assert extract_reply_quote(raw) == "山竹1公斤 团购价12"
