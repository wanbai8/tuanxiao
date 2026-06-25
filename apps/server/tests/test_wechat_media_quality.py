from shared.integrations.wechat_media import _sibling_full_dat, is_acceptable_image


def test_is_acceptable_image_rejects_small_thumb(tmp_path):
    thumb = tmp_path / "abc_t-xyz.jpg"
    thumb.write_bytes(b"x" * 23_000)
    assert is_acceptable_image(str(thumb)) is False


def test_is_acceptable_image_accepts_large_file(tmp_path):
    full = tmp_path / "abc-full.jpg"
    full.write_bytes(b"x" * 55_000)
    assert is_acceptable_image(str(full)) is True


def test_sibling_full_dat(tmp_path):
    thumb = tmp_path / "hash_t.dat"
    full = tmp_path / "hash.dat"
    thumb.write_bytes(b"t")
    full.write_bytes(b"f" * 100)
    assert _sibling_full_dat(str(thumb)) == str(full)
