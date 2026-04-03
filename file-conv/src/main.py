"""file-conv entry point — starts HTTP server and file watcher."""

import logging
import os
import sys
import threading
from pathlib import Path

from .config import config
from .watcher import create_watcher, scan_existing

DEFAULT_DEBOUNCE_SECONDS = 2.0
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8000


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main() -> None:
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    debounce = float(os.environ.get("DEBOUNCE_SECONDS", str(DEFAULT_DEBOUNCE_SECONDS)))
    host = os.environ.get("HOST", DEFAULT_HOST)
    port = int(os.environ.get("PORT", str(DEFAULT_PORT)))

    setup_logging(log_level)
    logger = logging.getLogger(__name__)

    # Ensure directories exist
    input_dir = config.input_dir
    output_dir = config.output_dir
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("file-conv starting")
    logger.info("Input:  %s", input_dir)
    logger.info("Output: %s", output_dir)

    # Phase 1: scan existing files
    scan_existing(input_dir, output_dir)

    # Phase 2: start watcher in a daemon thread
    observer: object | None = None

    def _start_observer() -> None:
        nonlocal observer
        observer = create_watcher(config.input_dir, config.output_dir, debounce)
        config.watcher_active = True

    _start_observer()

    # Register callback: restart watcher when directories change
    def _on_dirs_changed() -> None:
        nonlocal observer
        logger.info("Directories changed, restarting watcher...")
        if observer is not None:
            observer.stop()
            observer.join()
        _start_observer()

    config.on_dirs_changed(_on_dirs_changed)

    # Phase 3: start HTTP server (blocking)
    import uvicorn

    from .server import create_app

    app = create_app()
    logger.info("HTTP server starting on %s:%s", host, port)
    try:
        uvicorn.run(app, host=host, port=port, log_level=log_level.lower())
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        if observer is not None:
            observer.stop()
            observer.join()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
