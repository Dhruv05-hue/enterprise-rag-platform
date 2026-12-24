
from unittest.mock import patch

from app.ingestion.preprocessing_service import preprocess_pages


def test_preprocess_single_page():
    pages = [
        {"page_number": 1, "text": "  Hello   World  "}
    ]

    result = preprocess_pages(pages)

    assert len(result) == 1
    assert result[0]["text"] == "Hello World"
    assert result[0]["original_text"] == "  Hello   World  "
    assert result[0]["character_count"] == len("Hello World")


def test_preprocess_multiple_pages():
    pages = [
        {"page_number": 1, "text": "  First   page  "},
        {"page_number": 2, "text": "  Second   page  "},
        {"page_number": 3, "text": "  Third   page  "},
    ]

    result = preprocess_pages(pages)

    assert len(result) == 3

    assert result[0]["text"] == "First page"
    assert result[1]["text"] == "Second page"
    assert result[2]["text"] == "Third page"


def test_preprocess_preserves_original_text():
    original_text = "  Original   extracted text  "

    pages = [{"page_number": 1, "text": original_text}]

    result = preprocess_pages(pages)

    assert result[0]["original_text"] == original_text
    assert result[0]["text"] != original_text


def test_preprocess_updates_character_count():
    pages = [
        {"page_number": 1, "text": "  Hello   World  "}
    ]

    result = preprocess_pages(pages)

    assert result[0]["character_count"] == len(result[0]["text"])


def test_preprocess_removes_repeated_headers():
    pages = [
        {"page_number": 1, "text": "Company Header\nContent A"},
        {"page_number": 2, "text": "Company Header\nContent B"},
        {"page_number": 3, "text": "Company Header\nContent C"},
    ]

    result = preprocess_pages(pages)

    for page in result:
        assert "Company Header" not in page["text"]


def test_preprocess_removes_repeated_footers():
    pages = [
        {"page_number": 1, "text": "Content A\nCommon Footer"},
        {"page_number": 2, "text": "Content B\nCommon Footer"},
        {"page_number": 3, "text": "Content C\nCommon Footer"},
    ]

    result = preprocess_pages(pages)

    for page in result:
        assert "Common Footer" not in page["text"]


def test_preprocess_recalculates_character_count_after_removal():
    pages = [
        {"page_number": 1, "text": "Common Header\nContent A\nCommon Footer"},
        {"page_number": 2, "text": "Common Header\nContent B\nCommon Footer"},
        {"page_number": 3, "text": "Common Header\nContent C\nCommon Footer"},
    ]

    result = preprocess_pages(pages)

    for page in result:
        assert page["character_count"] == len(page["text"])


def test_preprocess_preserves_other_metadata():
    pages = [
        {
            "page_number": 1,
            "text": "  Hello   World  ",
            "quality": "high",
            "needs_ocr": False,
            "extraction_method": "native",
        }
    ]

    result = preprocess_pages(pages)

    assert result[0]["page_number"] == 1
    assert result[0]["quality"] == "high"
    assert result[0]["needs_ocr"] is False
    assert result[0]["extraction_method"] == "native"


def test_preprocess_empty_page_list():
    result = preprocess_pages([])

    assert result == []


def test_preprocess_keeps_content_when_no_repeated_lines():
    pages = [
        {"page_number": 1, "text": "Unique content A"},
        {"page_number": 2, "text": "Unique content B"},
        {"page_number": 3, "text": "Unique content C"},
    ]

    result = preprocess_pages(pages)

    assert result[0]["text"] == "Unique content A"
    assert result[1]["text"] == "Unique content B"
    assert result[2]["text"] == "Unique content C"
