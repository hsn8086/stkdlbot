# Sticker Downloader Bot

A Telegram bot for downloading and converting stickers (webp, webm, tgs) to image/video files.

## Features

- **Static Stickers**: Convert `.webp` to `.jpg` (white background) and `.png` (transparent).
- **Video Stickers**: Convert `.webm` to high-quality `.mp4`.
- **Animated Stickers**: Convert `.tgs` (Lottie) to `.gif`.
- **Pack Mode**: Combine multiple stickers into a single `.zip` file.
- **Group Support**: Download stickers by replying with `/download`.
- **Ad Support**: Insert ads via inline buttons based on probability.
- **Quota Limits**: Daily limits and package size limits to prevent abuse.

## Deployment

1. Rename `.env.example` to `.env` and fill in the details.
2. Edit `ad.json` using `ad.json.example` as a template.
3. Run with Docker:

```sh
docker-compose up -d --build
```

## Setup

For local setup without Docker, you will need `ffmpeg` installed on your system.

```sh
uv sync
uv run python -m sticker_downloader
```
