from sticker_downloader.sticker import StickerProcessor
from unittest.mock import patch
from PIL import Image


def test_process_webp(tmp_path):
    # Create fake webp
    webp_path = tmp_path / "test.webp"
    img = Image.new("RGBA", (100, 100), (255, 0, 0, 128))
    img.save(webp_path, "WEBP")

    jpg_path, png_path = StickerProcessor.process_webp(webp_path)

    assert jpg_path.exists()
    assert png_path.exists()

    with Image.open(jpg_path) as jpg:
        assert jpg.format == "JPEG"
        assert jpg.mode == "RGB"

    with Image.open(png_path) as png:
        assert png.format == "PNG"


@patch("subprocess.run")
def test_process_webm(mock_run, tmp_path):
    webm_path = tmp_path / "test.webm"
    webm_path.write_text("fake video")

    mp4_path = StickerProcessor.process_webm(webm_path)

    assert mp4_path == tmp_path / "test.mp4"
    mock_run.assert_called_once()
    args, kwargs = mock_run.call_args
    cmd = args[0]
    assert cmd[0] == "ffmpeg"
    assert str(webm_path) in cmd
    assert str(mp4_path) in cmd


@patch("sticker_downloader.sticker.LottieAnimation")
def test_process_tgs(mock_lottie, tmp_path):
    tgs_path = tmp_path / "test.tgs"
    tgs_path.write_text("fake lottie")

    gif_path = StickerProcessor.process_tgs(tgs_path)

    assert gif_path == tmp_path / "test.gif"
    mock_lottie.from_tgs.assert_called_once_with(str(tgs_path))
    mock_lottie.from_tgs.return_value.save_animation.assert_called_once_with(
        str(gif_path)
    )
