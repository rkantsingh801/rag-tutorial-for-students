#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

VENV_DIR="${SCRIPT_DIR}/.venv"
APP_HOST="${EXTRACTION_HOST:-127.0.0.1}"
APP_PORT="${EXTRACTION_PORT:-5000}"
APP_URL="http://${APP_HOST}:${APP_PORT}"

if [ ! -f "${VENV_DIR}/bin/activate" ] || [ ! -x "${VENV_DIR}/bin/python" ]; then
    echo "Creating virtual environment in ${VENV_DIR}..."
    rm -rf "${VENV_DIR}"
    python3 -m venv "${VENV_DIR}"
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

# Recreate the virtual environment if the project folder was moved or copied
if [ "${VIRTUAL_ENV:-}" != "${VENV_DIR}" ]; then
    echo "Detected relocated virtual environment; recreating in ${VENV_DIR}..."
    deactivate >/dev/null 2>&1 || true
    rm -rf "${VENV_DIR}"
    python3 -m venv "${VENV_DIR}"
    # shellcheck disable=SC1091
    source "${VENV_DIR}/bin/activate"
fi

if ! python -c "import pymupdf, flask, easyocr, docx, pptx, openpyxl, xlrd, bs4, faster_whisper" >/dev/null 2>&1; then
    echo "Installing dependencies from requirements.txt..."
    python -m pip install --upgrade pip
    python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
fi

if command -v xdg-open >/dev/null 2>&1; then
    (
        sleep 2
        xdg-open "${APP_URL}" >/dev/null 2>&1 || true
    ) &
fi

echo "Launching Document Extraction Studio at ${APP_URL}..."
exec python -m src.document_extraction.app
