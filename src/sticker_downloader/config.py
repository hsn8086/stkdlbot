from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str
    telegram_api_url: str | None = None
    proxy_url: str | None = None

    data_dir: str = "data"

    # 每天最大下载调用次数 (普通下载)
    daily_download_limit: int = 100

    # 每天最大打包次数
    max_pack_count_per_day: int = 10

    # 单次打包最大大小 (MB)
    max_pack_size_mb: int = 50

    # 机器人用户名，用于在消息结尾显示
    bot_username: str = "@nya_sticker_downloader_bot"

    # 日报发送目标 chat_id（为空则不发送日报）
    report_chat_id: int | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_data_dir(self) -> Path:
        d = Path(self.data_dir)
        d.mkdir(parents=True, exist_ok=True)
        return d
