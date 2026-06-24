from shared.integrations.wechat_avatar import is_valid_wxid, normalize_wxid
from shared.services.member_avatar_service import MemberAvatarService


def test_normalize_wxid():
    assert normalize_wxid("  mlc123 ") == "mlc123"
    assert is_valid_wxid("wxid_zij94mvwoq3u22")
    assert is_valid_wxid("46090394009@chatroom")
    assert not is_valid_wxid("")


def test_cache_filename():
    assert MemberAvatarService.cache_filename("mlc123") == "mlc123.jpg"
    assert MemberAvatarService.public_path("mlc123") == "/api/v1/member-avatars/mlc123.jpg"
