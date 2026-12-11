"""Utilities for removing duplicate text, boilerplate headers/footers, and rows during extraction."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from src.document_extraction.models import PageText


def normalize_line(line: str) -> str:
    """Collapse internal whitespace and strip outer spaces for duplicate comparison."""
    return " ".join(line.split())


def _is_nontrivial_line(normalized: str) -> bool:
    """Return True when a line is substantial enough to deduplicate non-consecutively."""
    return len(normalized) >= 12 or len(normalized.split()) >= 3


def deduplicate_text(text: str) -> str:
    """Remove consecutive duplicate lines, repeated non-trivial lines, and extra blank lines."""
    if not text:
        return ""

    cleaned: list[str] = []
    seen_nontrivial: set[str] = set()
    prev_norm: str | None = None
    last_was_blank = True

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            if not last_was_blank:
                cleaned.append("")
                last_was_blank = True
            prev_norm = None
            continue

        norm = normalize_line(stripped)
        if norm == prev_norm:
            continue

        if _is_nontrivial_line(norm):
            if norm in seen_nontrivial:
                continue
            seen_nontrivial.add(norm)

        cleaned.append(stripped)
        prev_norm = norm
        last_was_blank = False

    while cleaned and cleaned[-1] == "":
        cleaned.pop()

    return "\n".join(cleaned)


def _collapse_blank_lines(lines: list[str]) -> str:
    """Join lines while collapsing consecutive blank lines and trimming edges."""
    out: list[str] = []
    last_was_blank = True
    for line in lines:
        if not line:
            if not last_was_blank:
                out.append("")
                last_was_blank = True
        else:
            out.append(line)
            last_was_blank = False
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)


def deduplicate_pages(pages: Sequence[PageText]) -> list[PageText]:
    """Deduplicate lines within each page and strip repeated boilerplate across pages."""
    if not pages:
        return []

    per_page_lines: list[list[str]] = []
    page_freq: Counter[str] = Counter()

    for page in pages:
        page_cleaned = deduplicate_text(page.text)
        lines = page_cleaned.splitlines() if page_cleaned else []
        per_page_lines.append(lines)
        unique_norms = {normalize_line(line) for line in lines if line}
        for norm in unique_norms:
            page_freq[norm] += 1

    page_count = len(pages)
    short_line_threshold = (
        page_count if page_count <= 3 else max(3, (page_count * 7 + 9) // 10)
    )
    cross_page_duplicates: set[str] = set()
    if page_count >= 2:
        for norm, count in page_freq.items():
            if count < 2:
                continue
            if _is_nontrivial_line(norm) or count >= short_line_threshold:
                cross_page_duplicates.add(norm)

    seen_cross_page: set[str] = set()
    result: list[PageText] = []
    for page, lines in zip(pages, per_page_lines):
        filtered: list[str] = []
        for line in lines:
            if not line:
                filtered.append("")
                continue
            norm = normalize_line(line)
            if norm in cross_page_duplicates:
                if norm in seen_cross_page:
                    continue
                seen_cross_page.add(norm)
            filtered.append(line)

        final_text = _collapse_blank_lines(filtered)
        result.append(
            PageText(
                page_number=page.page_number,
                text=final_text,
                char_count=len(final_text),
            )
        )

    return result


def deduplicate_rows(rows: Sequence[Sequence[str]]) -> list[tuple[str, ...]]:
    """Remove empty rows and duplicate tabular rows while preserving order."""
    seen: set[tuple[str, ...]] = set()
    unique_rows: list[tuple[str, ...]] = []

    for row in rows:
        normalized_cells = tuple(normalize_line(str(cell)) for cell in row)
        if not any(normalized_cells):
            continue
        if normalized_cells in seen:
            continue
        seen.add(normalized_cells)
        unique_rows.append(normalized_cells)

    return unique_rows
