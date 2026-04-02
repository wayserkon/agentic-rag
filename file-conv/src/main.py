"""file-conv entry point — starts the file conversion watcher service."""

import logging
import os
import sys
from pathlib import Path

from .watcher import scan_existing, start_watcher

DEFAULT_INPUT_DIR = "./data/input"
DEFAULT_OUTPUT_DIR = "./data/output"
DEFAULT_DEBOUNCE_SECONDS = 2.0


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main() -> None:
    input_dir = Path(os.environ.get("INPUT_DIR", DEFAULT_INPUT_DIR))
    output_dir = Path(os.environ.get("OUTPUT_DIR", DEFAULT_OUTPUT_DIR))
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    debounce = float(os.environ.get("DEBOUNCE_SECONDS", str(DEFAULT_DEBOUNCE_SECONDS)))

    setup_logging(log_level)
    logger = logging.getLogger(__name__)

    logger.info("file-conv starting")
    logger.info("Input:  %s", input_dir.resolve())
    logger.info("Output: %s", output_dir.resolve())

    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Phase 1: scan and convert existing files
    scan_existing(input_dir, output_dir)

    # Phase 2: watch for new/modified files
    logger.info("Starting file watcher (Ctrl+C to stop)...")
    start_watcher(input_dir, output_dir, debounce)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
