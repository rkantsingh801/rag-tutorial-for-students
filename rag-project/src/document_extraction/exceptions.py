"""Custom exceptions for the Document Extraction Module."""


class DocumentExtractionError(Exception):
    """Base exception for all document extraction errors."""


class DataDirectoryError(DocumentExtractionError):
    """Raised when the configured data directory is missing or inaccessible."""


class PDFNotFoundError(DocumentExtractionError):
    """Raised when a target PDF file does not exist or is not a PDF."""


class EncryptedPDFError(DocumentExtractionError):
    """Raised when a PDF is password-protected and cannot be read without credentials."""


class CorruptedPDFError(DocumentExtractionError):
    """Raised when a PDF is malformed, unreadable, or structurally corrupted."""
