"""Configuration endpoints.

GET /api/config  — read current config
PUT /api/config  — update input_dir / output_dir, restarts watcher
"""

import logging

from fastapi import APIRouter

from ...config import config
from ..schemas import ConfigResponse, ConfigUpdateRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config", response_model=ConfigResponse)
async def get_config() -> ConfigResponse:
    """Get current configuration."""
    return ConfigResponse(**config.as_dict())


@router.put("/config", response_model=ConfigResponse)
async def update_config(req: ConfigUpdateRequest) -> ConfigResponse:
    """Update configuration. Restarts the watcher if directories change."""
    logger.info("Updating config: input_dir=%s, output_dir=%s", req.input_dir, req.output_dir)
    config.update(input_dir=req.input_dir, output_dir=req.output_dir)
    return ConfigResponse(**config.as_dict())
