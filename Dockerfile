FROM python:3.12-slim

# Install ffmpeg and build dependencies for rlottie if needed
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    ffmpeg \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependencies first for better caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy application
COPY src/ ./src/
COPY README.md ./

# Install the project
RUN uv sync --frozen --no-dev

# Set entrypoint
ENTRYPOINT ["uv", "run", "python", "-m", "sticker_downloader"]
