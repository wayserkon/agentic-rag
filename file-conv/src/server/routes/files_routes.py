"""File listing and conversion endpoints.

GET  /api/files           — list convertible files in input_dir
GET  /api/files/output    — list converted markdown files
POST /api/convert         — submit conversion job
GET  /api/convert/{job_id} — poll conversion progress
GET  /api/markdown/{name} — get markdown content
"""

import logging
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ...config import config
from ... import converter
from ..schemas import (
    ConvertJobResponse,
    ConvertRequest,
    ConvertResult,
    InputFile,
    InputFilesResponse,
    MarkdownResponse,
    OutputFile,
    OutputFilesResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["files"])

# In-memory job store
_jobs: dict[str, ConvertJobResponse] = {}


def _iter_input_files() -> list[InputFile]:
    """Scan input_dir for convertible files."""
    input_dir = config.input_dir
    output_dir = config.output_dir
    files: list[InputFile] = []

    if not input_dir.exists():
        return files

    for path in sorted(input_dir.iterdir()):
        if not path.is_file():
            continue
        ext = path.suffix.lower()
        if ext not in converter.SUPPORTED_EXTENSIONS:
            continue

        output_path = converter.get_output_path(path, output_dir)
        converted = output_path.exists()

        stat = path.stat()
        files.append(InputFile(
            name=path.name,
            size=stat.st_size,
            modified=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            extension=ext,
            converted=converted,
            output_name=output_path.name if converted else None,
        ))

    return files


def _iter_output_files() -> list[OutputFile]:
    """Scan output_dir for converted markdown files."""
    output_dir = config.output_dir
    files: list[OutputFile] = []

    if not output_dir.exists():
        return files

    for path in sorted(output_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() != ".md":
            continue

        stem = path.stem
        images_dir = output_dir / f"{stem}_images"
        image_count = 0
        images_dir_name = None

        if images_dir.exists() and images_dir.is_dir():
            images_dir_name = images_dir.name
            image_count = sum(1 for _ in images_dir.iterdir() if _.is_file())

        stat = path.stat()
        files.append(OutputFile(
            name=path.name,
            size=stat.st_size,
            modified=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            images_dir=images_dir_name,
            image_count=image_count,
        ))

    return files


def _run_conversion(job_id: str, filenames: list[str]) -> None:
    """Background worker: convert files one by one."""
    job = _jobs[job_id]
    results: list[ConvertResult] = []

    for filename in filenames:
        input_path = config.input_dir / filename
        if not input_path.exists():
            results.append(ConvertResult(file=filename, status="error", error="File not found"))
            job.completed += 1
            job.results = list(results)
            continue

        try:
            output_path = converter.convert(input_path, config.output_dir)
            results.append(ConvertResult(file=filename, status="success", output=output_path.name))
        except Exception as e:
            logger.error("Conversion failed for %s: %s", filename, e)
            results.append(ConvertResult(file=filename, status="error", error=str(e)))

        job.completed += 1
        job.results = list(results)

    job.status = "completed" if all(r.status == "success" for r in results) else "completed"


# --- Endpoints ---


@router.get("/files", response_model=InputFilesResponse)
async def list_input_files() -> InputFilesResponse:
    """List convertible files in the input directory."""
    return InputFilesResponse(files=_iter_input_files())


@router.get("/files/output", response_model=OutputFilesResponse)
async def list_output_files() -> OutputFilesResponse:
    """List converted markdown files in the output directory."""
    return OutputFilesResponse(files=_iter_output_files())


@router.post("/convert", response_model=ConvertJobResponse)
async def start_conversion(req: ConvertRequest) -> ConvertJobResponse:
    """Start a conversion job for the selected files."""
    if not req.files:
        raise HTTPException(status_code=400, detail="No files selected")

    job_id = uuid.uuid4().hex[:12]
    job = ConvertJobResponse(
        job_id=job_id,
        status="in_progress",
        total=len(req.files),
        completed=0,
    )
    _jobs[job_id] = job

    thread = threading.Thread(
        target=_run_conversion,
        args=(job_id, req.files),
        daemon=True,
    )
    thread.start()

    return job


@router.get("/convert/{job_id}", response_model=ConvertJobResponse)
async def get_job_status(job_id: str) -> ConvertJobResponse:
    """Get the status of a conversion job."""
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    return _jobs[job_id]


@router.get("/markdown/{name}", response_model=MarkdownResponse)
async def get_markdown(name: str) -> MarkdownResponse:
    """Get the content of a converted markdown file."""
    md_path = (config.output_dir / name).resolve()
    output_dir = config.output_dir.resolve()

    # Security: prevent path traversal
    if not str(md_path).startswith(str(output_dir)):
        raise HTTPException(status_code=403, detail="Access denied")
    if not md_path.exists() or not md_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    content = md_path.read_text(encoding="utf-8")
    stem = md_path.stem
    images_base_url = f"/api/images/{stem}"

    return MarkdownResponse(
        name=name,
        content=content,
        images_base_url=images_base_url,
    )
