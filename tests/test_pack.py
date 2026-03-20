import pytest
from sticker_downloader.pack import PackManager
import zipfile


@pytest.fixture
def pack_mgr(tmp_path):
    return PackManager(tmp_path)


def test_pack_manager(pack_mgr, tmp_path):
    chat_id = 789

    # Create fake files
    fake_jpg = tmp_path / "1.jpg"
    fake_jpg.write_text("fake jpg")

    fake_png = tmp_path / "1.png"
    fake_png.write_text("fake png")

    # Add files
    pack_mgr.add_file(chat_id, fake_jpg, "jpg")
    pack_mgr.add_file(chat_id, fake_png, "png")

    # Check directory structure
    user_dir = pack_mgr.get_user_pack_dir(chat_id)
    assert (user_dir / "jpg" / "1.jpg").exists()
    assert (user_dir / "png" / "1.png").exists()

    # Create zip
    zip_path = pack_mgr.create_zip(chat_id)
    assert zip_path is not None
    assert zip_path.exists()

    # Check zip contents
    with zipfile.ZipFile(zip_path, "r") as zf:
        namelist = zf.namelist()
        assert "jpg/1.jpg" in namelist
        assert "png/1.png" in namelist

    # Cleanup
    pack_mgr.cleanup_user(chat_id)
    assert not user_dir.exists()
    assert not zip_path.exists()
