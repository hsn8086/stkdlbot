import logging
from sticker_downloader.bot import StickerBot
from sticker_downloader.config import Settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def main() -> None:
    settings = Settings()
    bot = StickerBot(settings)
    bot.run()


if __name__ == "__main__":
    main()
