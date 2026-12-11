"""Data models representing PDF extraction outputs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PageText:
    """Raw extracted text for a single PDF page."""

    page_number: int
    text: str
    char_count: int


@dataclass
class ExtractionResult:
    """Result of extracting raw text from a single PDF document."""

    filename: str
    file_path: Path
    file_size_bytes: int
    page_count: int
    raw_text: str
    pages: list[PageText] = field(default_factory=list)
    status: str = "success"
    error_message: str | None = None
    extracted_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def char_count(self) -> int:
        """Return total character count of the extracted raw text."""
        return len(self.raw_text)

    @property
    def is_success(self) -> bool:
        """Return True if extraction completed without errors."""
        return self.status == "success"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the extraction result for UI rendering."""
        return {
            "filename": self.filename,
            "file_path": str(self.file_path),
            "file_size_bytes": self.file_size_bytes,
            "page_count": self.page_count,
            "char_count": self.char_count,
            "raw_text": self.raw_text,
            "pages": [asdict(page) for page in self.pages],
            "status": self.status,
            "error_message": self.error_message,
            "extracted_at": self.extracted_at,
        }


@dataclass
class BatchExtractionReport:
    """Aggregated report for scanning and extracting all PDFs in data/."""

    data_directory: Path
    total_files: int
    succeeded: int
    failed: int
    results: list[ExtractionResult] = field(default_factory=list)

    def to_summary_dict(self) -> dict[str, Any]:
        """Serialize batch summary metadata without large raw text payloads."""
        return {
            "data_directory": str(self.data_directory),
            "total_files": self.total_files,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "files": [
                {
                    "filename": item.filename,
                    "file_size_bytes": item.file_size_bytes,
                    "page_count": item.page_count,
                    "char_count": item.char_count,
                    "status": item.status,
                    "error_message": item.error_message,
                }
                for item in self.results
            ],
        }
