"""重跑进度 Redis 快照 + WebSocket 竞态回归。"""

from __future__ import annotations

import json
import uuid

from shared.services.reparse_progress import load_snapshot, publish


def test_publish_and_load_snapshot():
    uid = uuid.uuid4()
    publish(uid, total=13, done=0, pending=13, status="running")
    snap = load_snapshot(uid)
    assert snap is not None
    assert snap["total"] == 13
    assert snap["done"] == 0
    assert snap["status"] == "running"

    publish(uid, total=13, done=8, pending=5, status="running")
    snap2 = load_snapshot(uid)
    assert snap2["done"] == 8

    publish(uid, total=13, done=13, pending=0, status="done")
    snap3 = load_snapshot(uid)
    assert snap3["status"] == "done"
    assert snap3["done"] == 13


def test_late_subscriber_gets_snapshot_not_pubsub_only():
    """模拟：后台跑完才连 WS，应靠快照拿到最终进度。"""
    uid = uuid.uuid4()
    publish(uid, total=13, done=0, pending=13, status="running")
    publish(uid, total=13, done=13, pending=0, status="done")
    snap = load_snapshot(uid)
    assert snap is not None
    assert snap["done"] == 13
    assert snap["status"] == "done"
