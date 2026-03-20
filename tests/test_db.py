import pytest
from sticker_downloader.db import Database


@pytest.fixture
def temp_db(tmp_path):
    return Database(tmp_path)


def test_user_stats(temp_db):
    chat_id = 123

    # Initial
    stats = temp_db.get_user_stats(chat_id)
    assert stats["total_downloads"] == 0
    assert stats["daily_downloads"] == 0
    assert stats["daily_packs"] == 0

    # Increment download
    total = temp_db.increment_download(chat_id)
    assert total == 1

    stats = temp_db.get_user_stats(chat_id)
    assert stats["total_downloads"] == 1
    assert stats["daily_downloads"] == 1

    # Increment pack
    temp_db.increment_pack(chat_id)
    stats = temp_db.get_user_stats(chat_id)
    assert stats["daily_packs"] == 1


def test_pack_session(temp_db):
    chat_id = 456

    # No session
    assert temp_db.get_pack_session(chat_id) is None

    # Start session
    temp_db.start_pack_session(chat_id, message_id=999)
    session = temp_db.get_pack_session(chat_id)
    assert session is not None
    assert session["message_id"] == 999
    assert session["total_size"] == 0

    # Update size
    temp_db.update_pack_session_size(chat_id, 1024)
    session = temp_db.get_pack_session(chat_id)
    assert session["total_size"] == 1024

    # End session
    temp_db.end_pack_session(chat_id)
    assert temp_db.get_pack_session(chat_id) is None
