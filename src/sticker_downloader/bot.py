import logging
from pathlib import Path

from telebot import TeleBot, apihelper
from telebot.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    CallbackQuery,
)

from .ads import AdManager
from .config import Settings
from .db import Database
from .pack import PackManager
from .sticker import StickerProcessor

logger = logging.getLogger(__name__)


class StickerBot:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._configure_proxy()
        self._configure_api_url()
        self.bot = TeleBot(self.settings.telegram_bot_token)
        self.db = Database(self.settings.get_data_dir())
        self.ad_manager = AdManager("ad.json")
        self.pack_manager = PackManager(self.settings.get_data_dir())

        self.temp_dir = self.settings.get_data_dir() / "temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        self._setup_handlers()

    def _configure_proxy(self) -> None:
        if self.settings.proxy_url:
            apihelper.proxy = {
                "http": self.settings.proxy_url,
                "https": self.settings.proxy_url,
            }

    def _configure_api_url(self) -> None:
        if self.settings.telegram_api_url:
            base_url = self.settings.telegram_api_url.rstrip("/")
            apihelper.API_URL = f"{base_url}/bot{{0}}/{{1}}"

    def _setup_handlers(self) -> None:
        @self.bot.message_handler(commands=["start", "help"])
        def handle_help(message: Message) -> None:
            text = (
                "欢迎使用 Sticker Downloader Bot！\n\n"
                "• 私聊发送任何表情：自动提取并下载\n"
                "• 私聊发送 /pack：进入打包模式，连续发送表情后一键打包为 ZIP\n"
                "• 群聊回复表情并发送 /download：提取该表情\n"
            )
            self.bot.reply_to(message, text)

        @self.bot.message_handler(commands=["pack"], chat_types=["private"])
        def handle_pack_start(message: Message) -> None:
            chat_id = message.chat.id
            stats = self.db.get_user_stats(chat_id)
            if stats["daily_packs"] >= self.settings.max_pack_count_per_day:
                self.bot.reply_to(message, "❌ 今日打包次数已达上限")
                return

            self.db.start_pack_session(chat_id, message.message_id)
            self.pack_manager.cleanup_user(chat_id)  # clear any old files

            markup = InlineKeyboardMarkup()
            markup.add(
                InlineKeyboardButton("开始下载！", callback_data="pack_download")
            )
            self.bot.reply_to(
                message,
                "已进入打包模式 (限时5分钟)！\n请连续发送你要打包的表情，发送完毕后点击下方按钮：",
                reply_markup=markup,
            )

        @self.bot.callback_query_handler(func=lambda call: call.data == "pack_download")
        def handle_pack_download(call: CallbackQuery) -> None:
            chat_id = call.message.chat.id
            session = self.db.get_pack_session(chat_id)

            if not session:
                self.bot.answer_callback_query(
                    call.id, "打包会话已过期或不存在", show_alert=True
                )
                return

            self.bot.answer_callback_query(call.id, "正在打包中...")
            self.bot.edit_message_text(
                "📦 正在打包，请稍候...",
                chat_id=chat_id,
                message_id=call.message.message_id,
            )

            zip_path = self.pack_manager.create_zip(chat_id)
            if not zip_path:
                self.bot.edit_message_text(
                    "❌ 未收到任何表情，打包取消",
                    chat_id=chat_id,
                    message_id=call.message.message_id,
                )
                self.db.end_pack_session(chat_id)
                return

            # Check ad for pack (always shows ad for pack)
            markup = self._build_ad_markup(force=True)

            with open(zip_path, "rb") as f:
                self.bot.send_document(
                    chat_id,
                    f,
                    caption=f"打包完成！\n{self.settings.bot_username}",
                    reply_markup=markup,
                )

            self.bot.delete_message(chat_id, call.message.message_id)
            self.db.increment_pack(chat_id)
            self.db.end_pack_session(chat_id)
            self.pack_manager.cleanup_user(chat_id)

        @self.bot.message_handler(content_types=["sticker"], chat_types=["private"])
        def handle_private_sticker(message: Message) -> None:
            self._handle_sticker(message, message)

        @self.bot.message_handler(
            commands=["download"], chat_types=["group", "supergroup"]
        )
        def handle_group_download(message: Message) -> None:
            if not message.reply_to_message or not message.reply_to_message.sticker:
                self.bot.reply_to(message, "❌ 请回复一个表情")
                return
            self._handle_sticker(message.reply_to_message, message)

    def _handle_sticker(
        self, sticker_message: Message, target_message: Message
    ) -> None:
        chat_id = target_message.chat.id
        sticker = sticker_message.sticker

        if not sticker:
            return

        session = self.db.get_pack_session(chat_id)
        is_pack_mode = bool(session and target_message.chat.type == "private")

        # Stats check (only for normal download)
        if not is_pack_mode:
            stats = self.db.get_user_stats(chat_id)
            if stats["daily_downloads"] >= self.settings.daily_download_limit:
                self.bot.reply_to(target_message, "❌ 今日下载次数已达上限")
                return

        status_msg = None
        if not is_pack_mode:
            status_msg = self.bot.reply_to(target_message, "⏳ 处理中...")

        file_info = self.bot.get_file(sticker.file_id)
        file_bytes = self.bot.download_file(file_info.file_path)

        # Determine extension
        ext = ".webp"
        if sticker.is_video:
            ext = ".webm"
        elif sticker.is_animated:
            ext = ".tgs"

        temp_file = self.temp_dir / f"{sticker.file_id}{ext}"
        with open(temp_file, "wb") as f:
            f.write(file_bytes)

        if is_pack_mode and session:
            new_size = session["total_size"] + len(file_bytes)
            if new_size > self.settings.max_pack_size_mb * 1024 * 1024:
                self.bot.reply_to(target_message, "❌ 已达单次打包大小上限")
                temp_file.unlink(missing_ok=True)
                return
            self.db.update_pack_session_size(chat_id, len(file_bytes))

        # Process sticker
        files_to_send: list[tuple[Path, str]] = []  # path, category
        try:
            if ext == ".webp":
                jpg_path, png_path = StickerProcessor.process_webp(temp_file)
                files_to_send.extend([(jpg_path, "jpg"), (png_path, "png")])
            elif ext == ".webm":
                mp4_path = StickerProcessor.process_webm(temp_file)
                files_to_send.append((mp4_path, "mp4"))
            elif ext == ".tgs":
                gif_path = StickerProcessor.process_tgs(temp_file)
                files_to_send.append((gif_path, "gif"))

            if is_pack_mode:
                for f_path, cat in files_to_send:
                    self.pack_manager.add_file(chat_id, f_path, cat)
                self.bot.reply_to(
                    target_message, f"✅ 已添加 {len(files_to_send)} 个文件到打包队列"
                )
            else:
                total_downloads = self.db.increment_download(chat_id)
                self._send_files(
                    target_message, files_to_send, sticker.set_name, total_downloads
                )

        except Exception as e:
            logger.error("Error processing sticker: %s", e)
            if not is_pack_mode and status_msg:
                self.bot.edit_message_text(
                    "❌ 处理失败", chat_id, status_msg.message_id
                )
            else:
                self.bot.reply_to(target_message, "❌ 处理此表情失败")
        finally:
            temp_file.unlink(missing_ok=True)
            for f_path, _ in files_to_send:
                f_path.unlink(missing_ok=True)
            if status_msg:
                try:
                    self.bot.delete_message(chat_id, status_msg.message_id)
                except Exception:
                    pass

    def _build_ad_markup(
        self, force: bool = False, total_downloads: int = 0
    ) -> InlineKeyboardMarkup | None:
        if not force and total_downloads < 5:
            return None

        ads = self.ad_manager.get_ads()
        if not ads:
            return None

        markup = InlineKeyboardMarkup()
        for ad in ads:
            markup.add(InlineKeyboardButton(text=ad["title"], url=ad["url"]))
        return markup

    def _send_files(
        self,
        message: Message,
        files: list[tuple[Path, str]],
        set_name: str | None,
        total_downloads: int,
    ) -> None:
        caption = f"{self.settings.bot_username}"
        if set_name:
            set_url = f"https://t.me/addstickers/{set_name}"
            caption = f"<a href='{set_url}'>原贴纸包</a> | {caption}"

        markup = self._build_ad_markup(total_downloads=total_downloads)

        for i, (f_path, cat) in enumerate(files):
            # Only add caption and markup to the last file to avoid spamming
            current_caption = caption if i == len(files) - 1 else None
            current_markup = markup if i == len(files) - 1 else None

            with open(f_path, "rb") as f:
                if cat == "jpg":
                    self.bot.send_photo(
                        message.chat.id,
                        f,
                        caption=current_caption,
                        reply_markup=current_markup,
                        parse_mode="HTML",
                        reply_to_message_id=message.message_id,
                    )
                elif cat == "gif":
                    self.bot.send_animation(
                        message.chat.id,
                        f,
                        caption=current_caption,
                        reply_markup=current_markup,
                        parse_mode="HTML",
                        reply_to_message_id=message.message_id,
                    )
                elif cat == "mp4":
                    self.bot.send_video(
                        message.chat.id,
                        f,
                        caption=current_caption,
                        reply_markup=current_markup,
                        parse_mode="HTML",
                        reply_to_message_id=message.message_id,
                    )
                else:
                    self.bot.send_document(
                        message.chat.id,
                        f,
                        caption=current_caption,
                        reply_markup=current_markup,
                        parse_mode="HTML",
                        reply_to_message_id=message.message_id,
                    )

    def run(self) -> None:
        logger.info("Sticker Bot started")
        self.bot.infinity_polling(skip_pending=True)
