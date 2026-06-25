from uuid import uuid4

from shared.services.storefront_token_service import create_storefront_sid, decode_storefront_sid


def test_storefront_sid_roundtrip():
    sf_id = uuid4()
    uid = uuid4()
    sid = create_storefront_sid(storefront_id=sf_id, user_id=uid)
    got_sf, got_uid = decode_storefront_sid(sid)
    assert got_sf == sf_id
    assert got_uid == uid
