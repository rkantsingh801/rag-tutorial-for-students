"""Minimal Flask backend for the Document Extraction Module UI."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from src.document_extraction.config import ExtractionConfig, configure_logging
from src.document_extraction.exceptions import DataDirectoryError
from src.document_extraction.pdf_extractor import PDFExtractor


def _build_file_inventory(extractor: PDFExtractor) -> list[dict[str, Any]]:
    """Return sorted metadata entries for all supported files currently in data/."""
    data_dir = extractor.data_dir.resolve()
    entries: list[dict[str, Any]] = []
    for file_path in extractor.scan_supported_files():
        stat = file_path.stat()
        rel_name = file_path.resolve().relative_to(data_dir).as_posix()
        entries.append(
            {
                "name": rel_name,
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(
                    stat.st_mtime, tz=timezone.utc
                ).isoformat(),
            }
        )
    return entries


def _resolve_in_data_dir(data_dir: Path, relative_name: str) -> Path | None:
    """Resolve a user-supplied relative filename strictly within data_dir."""
    if not relative_name:
        return None
    base = data_dir.resolve()
    candidate = (base / relative_name).resolve()
    if not candidate.is_relative_to(base) or candidate == base:
        return None
    return candidate


def create_app(config: ExtractionConfig | None = None) -> Flask:
    """Create and configure the Flask application for PDF upload and extraction."""
    app_config = config or ExtractionConfig.from_env()
    app_config.data_dir.mkdir(parents=True, exist_ok=True)
    logger = configure_logging(
        logs_dir=app_config.logs_dir,
        level=app_config.log_level,
    )
    extractor = PDFExtractor(config=app_config, logger=logger)

    app = Flask(
        __name__,
        template_folder=str(app_config.templates_dir),
        static_folder=str(app_config.static_dir),
    )
    app.config["MAX_CONTENT_LENGTH"] = app_config.max_upload_bytes
    app.config["EXTRACTION_CONFIG"] = app_config

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_exc: RequestEntityTooLarge) -> tuple[Response, int]:
        logger.warning(
            "Rejected upload exceeding %d MB limit.", app_config.max_upload_size_mb
        )
        return (
            jsonify(
                {
                    "error": (
                        f"Uploaded file exceeds the {app_config.max_upload_size_mb} MB limit."
                    )
                }
            ),
            413,
        )

    @app.get("/")
    def index() -> str:
        files = _build_file_inventory(extractor)
        selected_name = request.args.get("file", "").strip()
        initial_result: dict[str, Any] | None = None

        if selected_name:
            target = _resolve_in_data_dir(app_config.data_dir, selected_name)
            if target is not None and target.exists():
                initial_result = extractor.extract_file_safe(target).to_dict()

        return render_template(
            "index.html",
            files=files,
            initial_result=initial_result,
            max_upload_mb=app_config.max_upload_size_mb,
        )

    @app.post("/upload")
    def upload_and_extract() -> tuple[Response, int]:
        uploaded = request.files.get("file")
        if uploaded is None or not uploaded.filename:
            return jsonify({"error": "Please select a file to upload."}), 400

        safe_name = secure_filename(uploaded.filename)
        allowed = {ext.lower() for ext in app_config.allowed_extensions}
        suffix = Path(safe_name).suffix.lower()
        if not safe_name or suffix not in allowed:
            logger.warning("Rejected unsupported upload: %s", uploaded.filename)
            return (
                jsonify(
                    {
                        "error": (
                            f"Unsupported file type '{suffix or 'unknown'}'. "
                            "Upload a supported document, spreadsheet, presentation, "
                            "image, video, audio, XML/HTML, or ZIP archive."
                        )
                    }
                ),
                400,
            )

        destination = app_config.data_dir / safe_name
        try:
            uploaded.save(destination)
            logger.info("Saved uploaded file to '%s'.", destination)
        except OSError as exc:
            logger.exception("Failed to save uploaded file '%s': %s", safe_name, exc)
            return jsonify({"error": f"Failed to store file in data/: {exc}"}), 500

        extraction_result = extractor.extract_file_safe(destination)
        files = _build_file_inventory(extractor)
        return (
            jsonify(
                {
                    "result": extraction_result.to_dict(),
                    "files": files,
                }
            ),
            200,
        )

    @app.get("/extract")
    def extract_existing() -> tuple[Response, int]:
        filename = request.args.get("file", "").strip()
        target = _resolve_in_data_dir(app_config.data_dir, filename)
        if target is None or not target.exists():
            return jsonify({"error": "Requested file was not found in data/."}), 404

        extraction_result = extractor.extract_file_safe(target)
        return jsonify({"result": extraction_result.to_dict()}), 200

    @app.post("/scan")
    def scan_all_pdfs() -> tuple[Response, int]:
        try:
            report = extractor.extract_all()
        except DataDirectoryError as exc:
            logger.error("Data directory scan error: %s", exc)
            return jsonify({"error": str(exc)}), 500

        return jsonify(report.to_summary_dict()), 200

    return app


def main() -> None:
    """Launch the Flask development server for the Document Extraction UI."""
    config = ExtractionConfig.from_env()
    logger = configure_logging(logs_dir=config.logs_dir, level=config.log_level)
    app = create_app(config=config)
    logger.info(
        "Starting Document Extraction UI at http://%s:%d",
        config.host,
        config.port,
    )
    app.run(host=config.host, port=config.port, debug=False)


if __name__ == "__main__":
    main()
