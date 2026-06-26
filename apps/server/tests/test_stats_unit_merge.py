"""统计汇总：同产品不同计数单位应合并。"""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock

from shared.models.order_line import OrderLine
from shared.models.product_catalog import ProductCatalog
from shared.services.stats_service import StatsService


def test_resolve_line_group_merges_bottle_and_fen():
    uid = uuid.uuid4()
    cid = uuid.uuid4()
    chat_id = uuid.uuid4()

    cat = MagicMock(spec=ProductCatalog)
    cat.id = cid
    cat.canonical_name = "牛奶"
    cat.unit = "瓶"
    cat.cover_image = ""

    def make_line(qty, unit):
        ol = MagicMock(spec=OrderLine)
        ol.catalog_id = cid
        ol.catalog_variant_id = None
        ol.product_name = "牛奶"
        ol.spec = ""
        ol.raw_text = "牛奶"
        ol.quantity = qty
        ol.unit = unit
        ol.chat_id = chat_id
        return ol

    db = MagicMock()
    svc = StatsService(db)
    catalogs = {cid: cat}
    variants = {}

    k1, _, _, u1, q1, _ = svc._resolve_line_group(
        uid, make_line(4, "瓶"), catalogs, variants, merge_across=False
    )
    k2, _, _, u2, q2, _ = svc._resolve_line_group(
        uid, make_line(2, "份"), catalogs, variants, merge_across=False
    )
    assert k1 == k2
    assert u1 == u2 == "瓶"
    assert q1 == 4 and q2 == 2


def test_resolve_line_group_merges_bag_and_fen():
    uid = uuid.uuid4()
    cid = uuid.uuid4()
    chat_id = uuid.uuid4()

    cat = MagicMock(spec=ProductCatalog)
    cat.id = cid
    cat.canonical_name = "馒头"
    cat.unit = "袋"
    cat.cover_image = ""

    def make_line(qty, unit):
        ol = MagicMock(spec=OrderLine)
        ol.catalog_id = cid
        ol.catalog_variant_id = None
        ol.product_name = "馒头"
        ol.spec = ""
        ol.raw_text = "馒头"
        ol.quantity = qty
        ol.unit = unit
        ol.chat_id = chat_id
        return ol

    svc = StatsService(MagicMock())
    catalogs = {cid: cat}

    k1, _, _, u1, _, _ = svc._resolve_line_group(
        uid, make_line(1, "袋"), catalogs, {}, merge_across=False
    )
    k2, _, _, u2, _, _ = svc._resolve_line_group(
        uid, make_line(1, "份"), catalogs, {}, merge_across=False
    )
    assert k1 == k2
    assert u1 == u2 == "袋"
