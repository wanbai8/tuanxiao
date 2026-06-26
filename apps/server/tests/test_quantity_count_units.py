"""个/份/盒 单位换算。"""

from analyzer.quantity import (
    bucket_count_unit,
    coerce_to_catalog_unit,
    count_units_compatible,
)


def test_count_units_compatible():
    assert count_units_compatible("个", "份")
    assert count_units_compatible("盒", "个")
    assert not count_units_compatible("个", "斤")


def test_coerce_to_catalog_unit():
    assert coerce_to_catalog_unit(2, "个", "份") == (2, "份")
    assert coerce_to_catalog_unit(3, "盒", "个") == (3, "个")
    assert coerce_to_catalog_unit(1, "份", "份") == (1, "份")
    assert coerce_to_catalog_unit(1, "份", "盒") == (1, "盒")
    assert coerce_to_catalog_unit(1, "份", "袋") == (1, "袋")
    assert coerce_to_catalog_unit(2, "份", "瓶") == (2, "瓶")
    assert coerce_to_catalog_unit(2, "份", "盒") == (2, "盒")
    assert coerce_to_catalog_unit(4, "瓶", "份") == (4, "份")


def test_bucket_count_unit():
    assert bucket_count_unit("个") == "份"
    assert bucket_count_unit("盒") == "份"
    assert bucket_count_unit("斤") == "斤"
