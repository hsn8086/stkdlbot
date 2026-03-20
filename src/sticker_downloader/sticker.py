import logging
import subprocess
from pathlib import Path

from PIL import Image
from rlottie_python import LottieAnimation

logger = logging.getLogger(__name__)


class StickerProcessor:
    @staticmethod
    def process_webp(input_path: str | Path) -> tuple[Path, Path]:
        """Convert WEBP to JPG (white background) and PNG (transparent)."""
        input_path = Path(input_path)
        jpg_path = input_path.with_suffix(".jpg")
        png_path = input_path.with_suffix(".png")

        with Image.open(input_path) as img:
            # Save PNG
            img.save(png_path, format="PNG")

            # Save JPG
            if img.mode in ("RGBA", "LA", "P"):
                # Create a white background image
                bg = Image.new("RGB", img.size, (255, 255, 255))
                # Paste the image on the background. Use image itself as mask if it has alpha
                if img.mode == "P":
                    img = img.convert("RGBA")
                bg.paste(img, mask=img.split()[3])
                bg.save(jpg_path, format="JPEG", quality=95)
            else:
                img.convert("RGB").save(jpg_path, format="JPEG", quality=95)

        return jpg_path, png_path

    @staticmethod
    def process_webm(input_path: str | Path) -> Path:
        """Convert WEBM video sticker to MP4."""
        input_path = Path(input_path)
        mp4_path = input_path.with_suffix(".mp4")

        # ffmpeg command for webm to mp4 (high quality, small size)
        # using libx264, scaling to even dimensions (required by h264), crf 23
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-vf",
            "scale='trunc(iw/2)*2:trunc(ih/2)*2'",
            "-an",  # no audio
            str(mp4_path),
        ]

        try:
            subprocess.run(
                cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE
            )
        except subprocess.CalledProcessError as e:
            logger.error("FFmpeg error: %s", e.stderr.decode())
            raise RuntimeError("Failed to convert WEBM to MP4") from e

        return mp4_path

    @staticmethod
    def process_tgs(input_path: str | Path) -> Path:
        """Convert TGS animated sticker to GIF."""
        input_path = Path(input_path)
        gif_path = input_path.with_suffix(".gif")

        try:
            anim = LottieAnimation.from_tgs(str(input_path))
            anim.save_animation(str(gif_path))
        except Exception as e:
            logger.error("rlottie error: %s", e)
            raise RuntimeError("Failed to convert TGS to GIF") from e

        return gif_path
