import logging
import shutil
import zipfile
from pathlib import Path

logger = logging.getLogger(__name__)


class PackManager:
    def __init__(self, data_dir: str | Path):
        self.pack_dir = Path(data_dir) / "packs"
        self.pack_dir.mkdir(parents=True, exist_ok=True)

    def get_user_pack_dir(self, chat_id: int) -> Path:
        user_dir = self.pack_dir / str(chat_id)
        user_dir.mkdir(parents=True, exist_ok=True)
        return user_dir

    def add_file(self, chat_id: int, file_path: Path, category: str) -> None:
        """
        category: 'jpg', 'png', 'gif', 'mp4'
        """
        user_dir = self.get_user_pack_dir(chat_id)
        category_dir = user_dir / category
        category_dir.mkdir(exist_ok=True)

        target_path = category_dir / file_path.name
        shutil.copy2(file_path, target_path)

    def create_zip(self, chat_id: int) -> Path | None:
        user_dir = self.get_user_pack_dir(chat_id)
        if not any(user_dir.iterdir()):
            return None

        zip_path = self.pack_dir / f"pack_{chat_id}.zip"

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for file_path in user_dir.rglob("*"):
                if file_path.is_file():
                    # Preserve folder structure like jpg/1.jpg
                    arcname = file_path.relative_to(user_dir)
                    zipf.write(file_path, arcname)

        return zip_path

    def cleanup_user(self, chat_id: int) -> None:
        user_dir = self.get_user_pack_dir(chat_id)
        if user_dir.exists():
            shutil.rmtree(user_dir, ignore_errors=True)

        zip_path = self.pack_dir / f"pack_{chat_id}.zip"
        if zip_path.exists():
            zip_path.unlink()
