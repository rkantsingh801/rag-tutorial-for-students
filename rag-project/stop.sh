#!/usr/bin/env bash
set -euo pipefail

APP_PATTERN="[s]rc\.document_extraction\.app"
APP_PORT="${EXTRACTION_PORT:-5000}"

get_pids() {
    local pids=""
    if command -v pgrep >/dev/null 2>&1; then
        pids="$(pgrep -f "${APP_PATTERN}" || true)"
    fi
    if [ -z "${pids}" ] && command -v lsof >/dev/null 2>&1; then
        pids="$(lsof -tiTCP:"${APP_PORT}" -sTCP:LISTEN 2>/dev/null || true)"
    fi
    echo "${pids}" | tr '\n' ' ' | xargs
}

PIDS="$(get_pids)"
if [ -z "${PIDS}" ]; then
    echo "No running Document Extraction Studio server found."
    exit 0
fi

echo "Stopping Document Extraction Studio server (PID: ${PIDS})..."
for pid in ${PIDS}; do
    kill -TERM "${pid}" 2>/dev/null || true
done

for _ in $(seq 1 10); do
    REMAINING="$(get_pids)"
    if [ -z "${REMAINING}" ]; then
        echo "Server stopped."
        exit 0
    fi
    sleep 0.5
done

REMAINING="$(get_pids)"
if [ -n "${REMAINING}" ]; then
    echo "Force stopping remaining process(es) (PID: ${REMAINING})..."
    for pid in ${REMAINING}; do
        kill -KILL "${pid}" 2>/dev/null || true
    done
fi

echo "Server stopped."
