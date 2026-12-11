"""Configuration and logging setup for the Document Extraction Module."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


DEFAULT_SUPPORTED_EXTENSIONS: tuple[str, ...] = (
    ".pdf",
    ".doc",
    ".docx",
    ".odt",
    ".rtf",
    ".txt",
    ".md",
    ".log",
    ".ppt",
    ".pptx",
    ".odp",
    ".xls",
    ".xlsx",
    ".xlsm",
    ".ods",
    ".csv",
    ".tsv",
    ".xml",
    ".html",
    ".htm",
    ".json",
    ".yaml",
    ".yml",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
    ".mp4",
    ".avi",
    ".mov",
    ".mkv",
    ".webm",
    ".m4v",
    ".wmv",
    ".flv",
    ".mp3",
    ".wav",
    ".m4a",
    ".ogg",
    ".flac",
    ".zip",
)


@dataclass(frozen=True)
class ExtractionConfig:
    """Immutable configuration for multi-format extraction and the local web UI."""

    project_root: Path = _PROJECT_ROOT
    data_dir: Path = _PROJECT_ROOT / "data"
    logs_dir: Path = _PROJECT_ROOT / "logs"
    templates_dir: Path = _PROJECT_ROOT / "templates"
    static_dir: Path = _PROJECT_ROOT / "static"
    allowed_extensions: tuple[str, ...] = DEFAULT_SUPPORTED_EXTENSIONS
    max_upload_size_mb: int = 100
    host: str = "127.0.0.1"
    port: int = 5000
    log_level: str = "INFO"
    enable_ocr_fallback: bool = True
    ocr_languages: tuple[str, ...] = ("ur", "en")
    ocr_dpi: int = 150
    ocr_min_text_chars: int = 100
    ocr_watermark_threshold: int = 175
    deduplicate_text: bool = True
    video_sample_interval_sec: float = 5.0
    video_max_frames: int = 8
    video_english_only: bool = True
    video_ocr_min_confidence: float = 0.45
    whisper_model_size: str = "base"
    audio_translate_to_english: bool = True
    archive_max_entries: int = 200
    archive_max_bytes: int = 200 * 1024 * 1024
    archive_max_depth: int = 2

    @classmethod
    def from_env(cls) -> ExtractionConfig:
        """Build configuration from environment variables with sensible defaults."""
        project_root = Path(
            os.getenv("RAG_PROJECT_ROOT", str(_PROJECT_ROOT))
        ).resolve()
        data_dir = Path(
            os.getenv("RAG_DATA_DIR", str(project_root / "data"))
        ).resolve()
        logs_dir = Path(
            os.getenv("RAG_LOGS_DIR", str(project_root / "logs"))
        ).resolve()
        host = os.getenv("EXTRACTION_HOST", "127.0.0.1")
        port = int(os.getenv("EXTRACTION_PORT", "5000"))
        max_upload_mb = int(os.getenv("EXTRACTION_MAX_UPLOAD_MB", "100"))
        log_level = os.getenv("EXTRACTION_LOG_LEVEL", "INFO").upper()
        enable_ocr = os.getenv("EXTRACTION_ENABLE_OCR", "true").strip().lower() not in {
            "0",
            "false",
            "no",
            "off",
        }
        deduplicate = os.getenv("EXTRACTION_DEDUPLICATE", "true").strip().lower() not in {
            "0",
            "false",
            "no",
            "off",
        }
        raw_langs = os.getenv("EXTRACTION_OCR_LANGS", "ur,en")
        ocr_languages = tuple(
            lang.strip() for lang in raw_langs.split(",") if lang.strip()
        ) or ("ur", "en")
        ocr_dpi = int(os.getenv("EXTRACTION_OCR_DPI", "150"))
        ocr_min_text_chars = int(os.getenv("EXTRACTION_OCR_MIN_TEXT_CHARS", "100"))
        ocr_watermark_threshold = int(
            os.getenv("EXTRACTION_OCR_WATERMARK_THRESHOLD", "175")
        )
        video_sample_interval_sec = float(
            os.getenv("EXTRACTION_VIDEO_INTERVAL_SEC", "5.0")
        )
        video_max_frames = int(os.getenv("EXTRACTION_VIDEO_MAX_FRAMES", "8"))
        video_english_only = os.getenv(
            "EXTRACTION_VIDEO_ENGLISH_ONLY", "true"
        ).strip().lower() not in {"0", "false", "no", "off"}
        video_ocr_min_confidence = float(
            os.getenv("EXTRACTION_VIDEO_OCR_MIN_CONF", "0.45")
        )
        whisper_model_size = os.getenv("EXTRACTION_WHISPER_MODEL", "base").strip() or "base"
        audio_translate_to_english = os.getenv(
            "EXTRACTION_AUDIO_TRANSLATE_EN", "true"
        ).strip().lower() not in {"0", "false", "no", "off"}

        return cls(
            project_root=project_root,
            data_dir=data_dir,
            logs_dir=logs_dir,
            templates_dir=project_root / "templates",
            static_dir=project_root / "static",
            max_upload_size_mb=max_upload_mb,
            host=host,
            port=port,
            log_level=log_level,
            enable_ocr_fallback=enable_ocr,
            ocr_languages=ocr_languages,
            ocr_dpi=ocr_dpi,
            ocr_min_text_chars=ocr_min_text_chars,
            ocr_watermark_threshold=ocr_watermark_threshold,
            deduplicate_text=deduplicate,
            video_sample_interval_sec=video_sample_interval_sec,
            video_max_frames=video_max_frames,
            video_english_only=video_english_only,
            video_ocr_min_confidence=video_ocr_min_confidence,
            whisper_model_size=whisper_model_size,
            audio_translate_to_english=audio_translate_to_english,
        )

    @property
    def max_upload_bytes(self) -> int:
        """Return maximum allowed upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024


def configure_logging(
    logs_dir: Path,
    level: str = "INFO",
    logger_name: str = "document_extraction",
) -> logging.Logger:
    """Configure and return a structured logger with console and rotating file output."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(logger_name)
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(numeric_level)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        filename=logs_dir / "extraction.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(numeric_level)
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger
