"""DOCX to Markdown converter using pandoc.

Produces HTML tables and extracts embedded images alongside the output.
"""

import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def _find_pandoc() -> str:
    """Locate the pandoc binary.

    Priority:
      1. static/pandoc.exe (Windows bundled)
      2. System PATH pandoc
    """
    # Check bundled binary (Windows)
    if sys.platform == "win32":
        bundled = Path(__file__).resolve().parent.parent / "static" / "pandoc.exe"
        if bundled.exists():
            logger.debug("Using bundled pandoc: %s", bundled)
            return str(bundled)

    # Fallback to system pandoc
    import shutil as _shutil

    pandoc = _shutil.which("pandoc")
    if pandoc:
        logger.debug("Using system pandoc: %s", pandoc)
        return pandoc

    raise FileNotFoundError(
        "pandoc not found. Place pandoc.exe in static/ or install pandoc system-wide."
    )


def convert(input_path: Path, output_path: Path) -> None:
    """Convert a DOCX file to Markdown via pandoc.

    Tables are emitted as raw HTML (all markdown table extensions disabled).
    Embedded images are extracted and placed alongside the output in
    ``<stem>_images/``.

    Args:
        input_path: Path to the .docx file.
        output_path: Path where the .md file will be written.

    Raises:
        RuntimeError: If pandoc exits with a non-zero status.
        FileNotFoundError: If pandoc is not available.
    """
    pandoc = _find_pandoc()

    images_dir_name = output_path.stem + "_images"
    images_dst = output_path.parent / images_dir_name
    temp_media = output_path.parent / f".pandoc_media_{output_path.stem}"

    # Disable all markdown table extensions so pandoc falls back to raw HTML
    cmd = [
        pandoc,
        str(input_path),
        "-f", "docx",
        "-t", "markdown-pipe_tables-grid_tables-multiline_tables-simple_tables",
        "--wrap=none",
        f"--extract-media={temp_media}",
        "-o", str(output_path),
    ]

    logger.debug("Running: %s", " ".join(cmd))

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            error_msg = result.stderr.strip() or f"pandoc exited with code {result.returncode}"
            raise RuntimeError(f"pandoc failed: {error_msg}")

        # Copy extracted images to the output images directory
        extracted_media = temp_media / "media"
        if extracted_media.exists() and extracted_media.is_dir():
            if images_dst.exists():
                shutil.rmtree(images_dst)
            shutil.copytree(extracted_media, images_dst)
            logger.debug("Copied images to %s", images_dst)

        # Rewrite image paths and strip pandoc size attributes
        if output_path.exists():
            content = output_path.read_text(encoding="utf-8")
            content = _rewrite_image_paths(content, images_dir_name)
            output_path.write_text(content, encoding="utf-8")

        logger.info("Converted DOCX: %s -> %s", input_path.name, output_path.name)

    finally:
        # Clean up temp media directory
        if temp_media.exists():
            shutil.rmtree(temp_media, ignore_errors=True)


def _rewrite_image_paths(content: str, images_dir_name: str) -> str:
    """Rewrite pandoc image references to use the output images directory.

    Pandoc may reference extracted media with paths like:
      - ``media/image1.png``
      - ``<temp_dir>/media/image1.png``
      - ``<temp_dir>\\media\\image1.png``

    Also strips pandoc size attributes: ``{width="..." height="..."}``.
    """
    # Replace image paths: anything ending with /media/<filename> or \media\<filename>
    content = re.sub(
        r"!\[([^\]]*)\]\([^)]*[/\\]media[/\\]([^)]+)\)",
        rf"![\1]({images_dir_name}/\2)",
        content,
    )
    # Strip pandoc size attributes after image references: ![](path){width="..." height="..."}
    content = re.sub(r"(!\[[^\]]*\]\([^)]+\))\{[^}]*\}", r"\1", content)
    return content
