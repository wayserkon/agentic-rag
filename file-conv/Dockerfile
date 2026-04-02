FROM python:3.13-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends pandoc && \
    rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency management
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy project files
COPY pyproject.toml .
COPY src/ src/

# Install Python dependencies (mineru pipeline backend + watchdog)
RUN uv pip install --system -U "mineru[pipeline]" && \
    uv pip install --system watchdog

# Create data directories
RUN mkdir -p /data/input /data/output

ENV INPUT_DIR=/data/input
ENV OUTPUT_DIR=/data/output
ENV LOG_LEVEL=INFO
ENV DEBOUNCE_SECONDS=2.0

CMD ["python", "-m", "src.main"]
