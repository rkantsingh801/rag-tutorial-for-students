"""Document Extraction Module for raw PDF text extraction using PyMuPDF."""

from src.document_extraction.config import ExtractionConfig, configure_logging
from src.document_extraction.exceptions import (
    CorruptedPDFError,
    DataDirectoryError,
    DocumentExtractionError,
    EncryptedPDFError,
    PDFNotFoundError,
)
from src.document_extraction.models import (
    BatchExtractionReport,
    ExtractionResult,
    PageText,
)
from src.document_extraction.pdf_extractor import DocumentExtractor, PDFExtractor

__all__ = [
    "BatchExtractionReport",
    "CorruptedPDFError",
    "DataDirectoryError",
    "DocumentExtractionError",
    "DocumentExtractor",
    "EncryptedPDFError",
    "ExtractionConfig",
    "ExtractionResult",
    "PDFExtractor",
    "PDFNotFoundError",
    "PageText",
    "configure_logging",
]
