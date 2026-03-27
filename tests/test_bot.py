from unittest.mock import MagicMock, patch

import pytest

from sticker_downloader.bot import StickerBot
from sticker_downloader.config import Settings


@pytest.fixture
def mock_settings():
    return Settings(
        telegram_bot_token="test_token",
        data_dir="data",
        daily_download_limit=10,
        max_pack_count_per_day=5,
        max_pack_size_mb=10,
        report_chat_id=123456,
        report_timezone="Asia/Shanghai",
    )


@patch("sticker_downloader.bot.TeleBot")
def test_bot_init(mock_telebot, mock_settings):
    bot = StickerBot(mock_settings)
    assert bot.settings == mock_settings
    assert bot.report_tz.key == "Asia/Shanghai"
    mock_telebot.assert_called_once_with("test_token")
    bot.bot.set_my_commands.assert_called_once()


@patch("sticker_downloader.bot.TeleBot")
def test_bot_init_invalid_timezone_falls_back_to_utc(mock_telebot):
    settings = Settings(
        telegram_bot_token="test_token",
        data_dir="data",
        report_chat_id=123456,
        report_timezone="Mars/Olympus",
    )

    bot = StickerBot(settings)

    assert bot.report_tz.key == "UTC"


@patch("sticker_downloader.bot.TeleBot")
def test_send_daily_report_uses_configured_chat(mock_telebot, mock_settings):
    bot = StickerBot(mock_settings)
    bot.db.get_daily_report = MagicMock(
        return_value={
            "date": "2026-03-27",
            "total_calls": 3,
            "total_packs": 1,
            "unique_users": 2,
            "ad_triggers": {"Ad A": 4},
        }
    )

    bot._send_daily_report()

    bot.bot.send_message.assert_called_once()
    args, _ = bot.bot.send_message.call_args
    assert args[0] == 123456
    assert "2026-03-27" in args[1]


@patch("sticker_downloader.bot.TeleBot")
def test_register_commands_includes_report_when_configured(mock_telebot, mock_settings):
    bot = StickerBot(mock_settings)

    args, _ = bot.bot.set_my_commands.call_args
    commands = args[0]

    assert any(command.command == "report" for command in commands)


@patch("sticker_downloader.bot.TeleBot")
def test_register_commands_excludes_report_when_not_configured(mock_telebot):
    settings = Settings(
        telegram_bot_token="test_token",
        data_dir="data",
    )

    bot = StickerBot(settings)

    args, _ = bot.bot.set_my_commands.call_args
    commands = args[0]

    assert all(command.command != "report" for command in commands)
