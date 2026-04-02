"""PDF to Markdown converter using MinerU (mineru CLI)."""

import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def _find_mineru() -> str:
    """Locate the mineru CLI binary.

    Priority:
      1. venv/bin mineru (same Python environment)
      2. System PATH mineru
    """
    # Check in current venv
    venv_bin = Path(sys.executable).parent
    candidate = venv_bin / ("mineru.exe" if sys.platform == "win32" else "mineru")
    if candidate.exists():
        logger.debug("Using venv mineru: %s", candidate)
        return str(candidate)

    # Fallback to system PATH
    import shutil as _shutil

    mineru = _shutil.which("mineru")
    if mineru:
        logger.debug("Using system mineru: %s", mineru)
        return mineru

    raise FileNotFoundError(
        "mineru not found. Install with: uv pip install 'mineru[pipeline]'"
    )


def convert(input_path: Path, output_path: Path) -> None:
    """Convert a PDF file to Markdown via MinerU CLI.

    Args:
        input_path: Path to the .pdf file.
        output_path: Path where the .md file will be written.

    Raises:
        RuntimeError: If mineru exits with a non-zero status.
        FileNotFoundError: If mineru is not available.
    """
    mineru = _find_mineru()

    # MinerU writes output to a temp directory, then we extract the .md
    tmp_output = output_path.parent / f".mineru_{output_path.stem}"

    cmd = [
        mineru,
        "-p",
        str(input_path),
        "-o",
        str(tmp_output),
        "-b",
        "pipeline",
        "-l",
        "ch",
    ]

    logger.debug("Running: %s", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=1800,  # 30 min max for large PDFs
        )

        if result.returncode != 0:
            error_msg = result.stderr.strip() or f"mineru exited with code {result.returncode}"
            raise RuntimeError(f"mineru failed: {error_msg}")

        # Find the generated .md file in MinerU's output structure:
        # tmp_output/<stem>/auto/<stem>.md
        md_file = _find_output_md(tmp_output, input_path.stem)
        if md_file is None:
            raise RuntimeError(
                f"mineru completed but no .md output found in {tmp_output}"
            )

        # Copy images directory alongside the output .md if present
        images_src = md_file.parent / "images"
        images_dst = output_path.parent / (output_path.stem + "_images")
        if images_src.exists() and images_src.is_dir():
            if images_dst.exists():
                shutil.rmtree(images_dst)
            shutil.copytree(images_src, images_dst)
            logger.debug("Copied images to %s", images_dst)

        # Copy the .md file to the final output path
        shutil.copy2(md_file, output_path)

        # Rewrite image paths: MinerU outputs "images/xxx" but we use "<stem>_images/xxx"
        images_dir_name = output_path.stem + "_images"
        content = output_path.read_text(encoding="utf-8")
        content = re.sub(
            r"!\[([^\]]*)\]\(images/", rf"![\1]({images_dir_name}/", content
        )
        output_path.write_text(content, encoding="utf-8")

        logger.info("Converted PDF: %s -> %s", input_path.name, output_path.name)

    finally:
        # Clean up MinerU temp output directory
        if tmp_output.exists():
            shutil.rmtree(tmp_output, ignore_errors=True)


def _find_output_md(base_dir: Path, stem: str) -> Path | None:
    """Find the generated .md file in MinerU's output directory structure."""
    # Expected: base_dir/<stem>/auto/<stem>.md
    candidate = base_dir / stem / "auto" / (stem + ".md")
    if candidate.exists():
        return candidate

    # Fallback: search for any .md file in the output tree
    for md_file in base_dir.rglob("*.md"):
        return md_file

    return None
