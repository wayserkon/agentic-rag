"""File type dispatcher — routes files to the appropriate converter."""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".pdf": "pdf",
    ".docx": "docx",
}


class ConversionError(Exception):
    """Raised when a file conversion fails."""


def get_output_path(input_path: Path, output_dir: Path) -> Path:
    """Derive the output .md path from an input file path."""
    return output_dir / (input_path.stem + ".md")


def convert(input_path: Path, output_dir: Path) -> Path:
    """Convert a single file to Markdown.

    Args:
        input_path: Path to the source file.
        output_dir: Directory where the .md output will be written.

    Returns:
        Path to the generated Markdown file.

    Raises:
        ConversionError: If the conversion itself fails.
        ValueError: If the file extension is not supported.
    """
    ext = input_path.suffix.lower()
    kind = SUPPORTED_EXTENSIONS.get(ext)
    if kind is None:
        raise ValueError(f"Unsupported file type: {ext}")

    output_path = get_output_path(input_path, output_dir)

    logger.info("Converting %s (%s) -> %s", input_path.name, kind, output_path.name)

    try:
        if kind == "pdf":
            from . import pdf_converter

            pdf_converter.convert(input_path, output_path)
        elif kind == "docx":
            from . import docx_converter

            docx_converter.convert(input_path, output_path)
    except ConversionError:
        raise
    except Exception as e:
        raise ConversionError(f"Failed to convert {input_path.name}: {e}") from e

    logger.info("Done: %s -> %s", input_path.name, output_path.name)
    return output_path
