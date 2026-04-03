"""Pydantic models for API request/response validation."""

from datetime import datetime

from pydantic import BaseModel, Field


class ConfigResponse(BaseModel):
    input_dir: str
    output_dir: str
    watcher_active: bool


class ConfigUpdateRequest(BaseModel):
    input_dir: str | None = None
    output_dir: str | None = None


class InputFile(BaseModel):
    name: str
    size: int
    modified: datetime
    extension: str
    converted: bool
    output_name: str | None = None


class InputFilesResponse(BaseModel):
    files: list[InputFile]


class OutputFile(BaseModel):
    name: str
    size: int
    modified: datetime
    images_dir: str | None = None
    image_count: int = 0


class OutputFilesResponse(BaseModel):
    files: list[OutputFile]


class ConvertRequest(BaseModel):
    files: list[str]


class ConvertResult(BaseModel):
    file: str
    status: str  # "success" | "error"
    output: str | None = None
    error: str | None = None


class ConvertJobResponse(BaseModel):
    job_id: str
    status: str  # "in_progress" | "completed" | "failed"
    total: int
    completed: int
    results: list[ConvertResult] = Field(default_factory=list)


class MarkdownResponse(BaseModel):
    name: str
    content: str
    images_base_url: str
