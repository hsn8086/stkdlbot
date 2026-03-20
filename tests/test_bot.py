import pytest
from unittest.mock import MagicMock, patch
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
    )


@patch("sticker_downloader.bot.TeleBot")
def test_bot_init(mock_telebot, mock_settings):
    bot = StickerBot(mock_settings)
    assert bot.settings == mock_settings
    mock_telebot.assert_called_once_with("test_token")
