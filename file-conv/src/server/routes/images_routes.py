"""Image serving endpoint.

Maps /api/images/{md_stem}/{filename} to <output_dir>/<md_stem>_images/<filename>.
Validates paths to prevent directory traversal.
"""

import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ...config import config

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/images", tags=["images"])


@router.get("/{md_stem}/{filename:path}")
async def serve_image(md_stem: str, filename: str) -> FileResponse:
    """Serve an image file from the output images directory."""
    output_dir = config.output_dir
    images_dir = output_dir / f"{md_stem}_images"
    image_path = (images_dir / filename).resolve()

    # Security: prevent path traversal
    if not str(image_path).startswith(str(images_dir.resolve())):
        raise HTTPException(status_code=403, detail="Access denied")

    if not image_path.exists() or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Image not found")

    return FileResponse(image_path)
