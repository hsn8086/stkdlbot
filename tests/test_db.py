from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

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


def test_record_call(temp_db):
    temp_db.record_call(100)
    temp_db.record_call(100)
    temp_db.record_call(200)

    report = temp_db.get_daily_report()
    assert report["total_calls"] == 3
    assert report["unique_users"] == 2


def test_record_pack_call(temp_db):
    temp_db.record_pack_call(100)

    report = temp_db.get_daily_report()
    assert report["total_packs"] == 1
    assert report["unique_users"] == 1


def test_record_ad_trigger(temp_db):
    temp_db.record_ad_trigger("Ad A")
    temp_db.record_ad_trigger("Ad A")
    temp_db.record_ad_trigger("Ad B")

    report = temp_db.get_daily_report()
    assert report["ad_triggers"] == {"Ad A": 2, "Ad B": 1}


def test_daily_report_empty(temp_db):
    report = temp_db.get_daily_report()
    assert report["total_calls"] == 0
    assert report["total_packs"] == 0
    assert report["unique_users"] == 0
    assert report["ad_triggers"] == {}


def test_db_uses_configured_timezone_for_dates(tmp_path):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz == ZoneInfo("Asia/Shanghai")
            return datetime(2026, 3, 27, 0, 30, tzinfo=tz)

    db = Database(tmp_path, ZoneInfo("Asia/Shanghai"))

    with patch("sticker_downloader.db.datetime", FixedDateTime):
        assert db._get_today_date() == "2026-03-27"
