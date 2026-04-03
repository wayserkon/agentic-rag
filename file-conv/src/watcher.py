"""File system watcher — detects new/modified files in input directory."""

import logging
import time
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from . import converter

logger = logging.getLogger(__name__)


class ConversionHandler(FileSystemEventHandler):
    """Watchdog handler that triggers conversion for supported file types."""

    def __init__(self, output_dir: Path, debounce_seconds: float = 2.0) -> None:
        self._output_dir = output_dir
        self._debounce_seconds = debounce_seconds
        self._last_processed: dict[Path, float] = {}

    def _should_process(self, path: Path) -> bool:
        """Check if the file extension is supported and debounce duplicate events."""
        if path.suffix.lower() not in converter.SUPPORTED_EXTENSIONS:
            return False

        now = time.monotonic()
        last_time = self._last_processed.get(path, 0.0)
        if now - last_time < self._debounce_seconds:
            return False

        self._last_processed[path] = now
        return True

    def on_created(self, event) -> None:
        path = Path(event.src_path)
        if self._should_process(path):
            logger.info("File created: %s", path.name)
            self._convert(path)

    def on_modified(self, event) -> None:
        path = Path(event.src_path)
        if self._should_process(path):
            logger.info("File modified: %s", path.name)
            self._convert(path)

    def _convert(self, path: Path) -> None:
        """Attempt to convert a file, logging any errors."""
        try:
            converter.convert(path, self._output_dir)
        except converter.ConversionError as e:
            logger.error("Conversion failed for %s: %s", path.name, e)
        except ValueError as e:
            logger.warning("Skipped %s: %s", path.name, e)
        except NotImplementedError as e:
            logger.warning("Skipped %s: %s", path.name, e)


def scan_existing(input_dir: Path, output_dir: Path) -> None:
    """Scan and convert all existing supported files in the input directory."""
    logger.info("Scanning existing files in %s", input_dir)
    count = 0
    for path in sorted(input_dir.iterdir()):
        if not path.is_file():
            continue
        if path.suffix.lower() not in converter.SUPPORTED_EXTENSIONS:
            continue

        output_path = converter.get_output_path(path, output_dir)
        if output_path.exists():
            logger.debug("Skipping (output exists): %s", path.name)
            continue

        logger.info("Converting existing file: %s", path.name)
        try:
            converter.convert(path, output_dir)
            count += 1
        except (converter.ConversionError, NotImplementedError, ValueError) as e:
            logger.error("Failed to convert %s: %s", path.name, e)

    logger.info("Initial scan complete: converted %d file(s)", count)


def create_watcher(
    input_dir: Path,
    output_dir: Path,
    debounce_seconds: float = 2.0,
) -> Observer:
    """Create and start a file system watcher (non-blocking).

    Returns the Observer instance so the caller can manage its lifecycle.
    """
    handler = ConversionHandler(output_dir, debounce_seconds)
    observer = Observer()
    observer.schedule(handler, str(input_dir), recursive=False)
    observer.start()
    logger.info("Watching %s for changes...", input_dir)
    return observer


def start_watcher(input_dir: Path, output_dir: Path, debounce_seconds: float = 2.0) -> None:
    """Start the file system watcher (blocking call)."""
    observer = create_watcher(input_dir, output_dir, debounce_seconds)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down watcher...")
        observer.stop()
    observer.join()
