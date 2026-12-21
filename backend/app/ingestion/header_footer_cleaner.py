
from collections import Counter
import re


FOOTER_PATTERNS = [
    re.compile(
        r"NORTHSTAR TECHNOLOGIES\s*\|\s*FICTIONAL TRAINING DOCUMENT\s*PAGE\s*\d+",
        re.IGNORECASE
    )
]

def is_footer_pattern(line: str) -> bool:
    normalized_line = line.strip()

    return any(
        pattern.search(normalized_line)
        for pattern in FOOTER_PATTERNS
    )

def normalize_boundary_line(line: str) -> str:

    normalized = line.strip().lower()

    # First normalize patterns like "1 of 15"
    normalized = re.sub(
        r"\b\d+\s+of\s+\d+\b",
        "<PAGE> of <PAGE>",
        normalized
    )

    # Then normalize patterns like "Page 3"
    normalized = re.sub(
        r"\bpage\s+\d+\b",
        "page <PAGE>",
        normalized
    )

    return normalized

def find_repeated_lines(
    pages: list[dict],
    frequency_threshold: float = 0.6,
    boundary_lines: int = 2
) -> set[str]:

    line_counter = Counter()
    total_pages = len(pages)

    if total_pages < 3:
        return set()

    for page in pages:
        lines = page["text"].splitlines()

        candidate_lines = (
            lines[:boundary_lines] + lines[-boundary_lines:]
        )

        page_candidates = {
            normalize_boundary_line(line)
            for line in candidate_lines
            if line.strip()
        }

        line_counter.update(page_candidates)

    repeated_lines = {
        line
        for line, count in line_counter.items()
        if count / total_pages >= frequency_threshold
    }

    return repeated_lines



def remove_repeated_lines(
    pages: list[dict],
    repeated_lines: set[str],
    boundary_lines: int = 2
) -> list[dict]:

    cleaned_pages = []

    for page in pages:
        lines = page["text"].splitlines()
        cleaned_lines = []

        for index, line in enumerate(lines):

            normalized_line = normalize_boundary_line(line)

            is_boundary = (
                index < boundary_lines
                or index >= len(lines) - boundary_lines
            )

            if is_boundary and normalized_line in repeated_lines:
                continue

            cleaned_lines.append(line)

        cleaned_text = "\n".join(cleaned_lines).strip()

        cleaned_page = {
            **page,
            "text": cleaned_text
        }

        cleaned_pages.append(cleaned_page)

    return cleaned_pages