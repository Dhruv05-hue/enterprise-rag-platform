
import pytest

from app.ingestion.header_footer_cleaner import (
    is_footer_pattern,
    normalize_boundary_line,
    find_repeated_lines,
    remove_repeated_lines,
)


# --------------------------------------------------
# is_footer_pattern()
# --------------------------------------------------

def test_is_footer_pattern_detects_valid_footer():
    line = (
        "NORTHSTAR TECHNOLOGIES | "
        "FICTIONAL TRAINING DOCUMENT PAGE 5"
    )

    assert is_footer_pattern(line) is True


def test_is_footer_pattern_is_case_insensitive():
    line = (
        "northstar technologies | "
        "fictional training document page 5"
    )

    assert is_footer_pattern(line) is True


def test_is_footer_pattern_rejects_invalid_footer():
    assert is_footer_pattern("Ordinary document content") is False


# --------------------------------------------------
# normalize_boundary_line()
# --------------------------------------------------

def test_normalize_boundary_line_removes_extra_whitespace():
    result = normalize_boundary_line("   Company Report   ")

    assert result == "company report"


def test_normalize_boundary_line_normalizes_page_number():
    result = normalize_boundary_line("Page 5")

    assert result == "page <PAGE>"


def test_normalize_boundary_line_normalizes_page_count():
    result = normalize_boundary_line("5 of 20")

    assert result == "<PAGE> of <PAGE>"


def test_normalize_boundary_line_normalizes_multiple_patterns():
    result = normalize_boundary_line("PAGE 5 - 5 OF 20")

    assert result == "page <PAGE> - <PAGE> of <PAGE>"


# --------------------------------------------------
# find_repeated_lines()
# --------------------------------------------------

def test_find_repeated_lines_requires_at_least_three_pages():
    pages = [
        {"text": "Company Header\nPage 1"},
        {"text": "Company Header\nPage 2"},
    ]

    result = find_repeated_lines(pages)

    assert result == set()


def test_find_repeated_lines_detects_repeated_headers_and_footers():
    pages = [
        {"text": "Company Header\nContent A\nPage 1"},
        {"text": "Company Header\nContent B\nPage 2"},
        {"text": "Company Header\nContent C\nPage 3"},
    ]

    result = find_repeated_lines(
        pages,
        frequency_threshold=0.6,
        boundary_lines=1,
    )

    assert result == {
        "company header",
        "page <PAGE>",
    }


def test_find_repeated_lines_respects_frequency_threshold():
    pages = [
        {"text": "Company Header\nContent A\nFooter"},
        {"text": "Company Header\nContent B\nFooter"},
        {"text": "Different Header\nContent C\nFooter"},
    ]

    result = find_repeated_lines(
        pages,
        frequency_threshold=0.8,
        boundary_lines=1,
    )

    assert result == {"footer"}


def test_find_repeated_lines_ignores_blank_boundary_lines():
    pages = [
        {"text": "\nContent A\nFooter"},
        {"text": "\nContent B\nFooter"},
        {"text": "\nContent C\nFooter"},
    ]

    result = find_repeated_lines(
        pages,
        boundary_lines=1,
    )

    assert result == {"footer"}


# --------------------------------------------------
# remove_repeated_lines()
# --------------------------------------------------

def test_remove_repeated_lines_removes_boundary_content():
    pages = [
        {
            "page_number": 1,
            "text": (
                "Company Header\n"
                "Important content\n"
                "Page 1"
            ),
            "quality": "high",
        }
    ]

    result = remove_repeated_lines(
        pages,
        {
            "company header",
            "page <PAGE>",
        },
        boundary_lines=1,
    )

    assert len(result) == 1
    assert result[0]["text"] == "Important content"


def test_remove_repeated_lines_preserves_matching_middle_content():
    pages = [
        {
            "page_number": 1,
            "text": (
                "Company Header\n"
                "Important content\n"
                "Company Header\n"
                "Page 1"
            ),
        }
    ]

    result = remove_repeated_lines(
        pages,
        {
            "company header",
            "page <PAGE>",
        },
        boundary_lines=1,
    )

    assert result[0]["text"] == (
        "Important content\nCompany Header"
    )


def test_remove_repeated_lines_preserves_page_metadata():
    pages = [
        {
            "page_number": 1,
            "text": "Header\nContent\nFooter",
            "quality": "high",
            "needs_ocr": False,
        }
    ]

    result = remove_repeated_lines(
        pages,
        {"header", "footer"},
        boundary_lines=1,
    )

    assert result[0]["page_number"] == 1
    assert result[0]["quality"] == "high"
    assert result[0]["needs_ocr"] is False
    assert result[0]["text"] == "Content"


def test_remove_repeated_lines_handles_empty_repeated_set():
    pages = [
        {
            "page_number": 1,
            "text": "Header\nContent\nFooter",
        }
    ]

    result = remove_repeated_lines(
        pages,
        set(),
        boundary_lines=1,
    )

    assert result[0]["text"] == "Header\nContent\nFooter"
