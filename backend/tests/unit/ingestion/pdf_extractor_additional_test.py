
from unittest.mock import MagicMock, patch

import pytest

from app.ingestion import pdf_extractor


def test_assess_page_quality_for_empty_text():
    result = pdf_extractor.assess_page_quality("   \n ")

    assert result == {
        "quality": "empty",
        "needs_ocr": True,
        "character_count": 0,
    }


def test_assess_page_quality_for_short_text():
    result = pdf_extractor.assess_page_quality("Short text")

    assert result["quality"] == "poor"
    assert result["needs_ocr"] is True
    assert result["character_count"] == len("Short text")

def test_assess_page_quality_for_replacement_characters():
    text = "This is a sufficiently long sentence " + ("\ufffd" * 10)

    result = pdf_extractor.assess_page_quality(text)

    assert result["quality"] == "poor"
    assert result["needs_ocr"] is True


def test_assess_page_quality_for_good_text():
    text = "This is a sufficiently long document sentence for testing."

    result = pdf_extractor.assess_page_quality(text)

    assert result["quality"] == "good"
    assert result["needs_ocr"] is False
    assert result["character_count"] == len(text)


def test_extract_pdf_uses_native_extraction():
    page = MagicMock()
    page.get_text.return_value = (
        "This is a sufficiently long native extracted PDF text."
    )

    pdf = MagicMock()
    pdf.__enter__.return_value = [page]
    pdf.__exit__.return_value = False

    with patch.object(pdf_extractor.pymupdf, "open", return_value=pdf):
        with patch.object(
            pdf_extractor,
            "extract_page_with_ocr",
        ) as mock_ocr:
            result = pdf_extractor.extract_pdf("sample.pdf")

    mock_ocr.assert_not_called()

    assert len(result) == 1
    assert result[0]["extraction_method"] == "native"
    assert result[0]["needs_ocr"] is False
    assert result[0]["page_number"] == 1


def test_extract_pdf_uses_ocr_for_poor_native_text():
    page = MagicMock()
    page.get_text.return_value = "Too short"

    pdf = MagicMock()
    pdf.__enter__.return_value = [page]
    pdf.__exit__.return_value = False

    ocr_text = "This is a sufficiently long OCR extracted document sentence."

    with patch.object(pdf_extractor.pymupdf, "open", return_value=pdf):
        with patch.object(
            pdf_extractor,
            "extract_page_with_ocr",
            return_value=ocr_text,
        ) as mock_ocr:
            result = pdf_extractor.extract_pdf("sample.pdf")

    mock_ocr.assert_called_once_with(page)

    assert result[0]["text"] == ocr_text
    assert result[0]["extraction_method"] == "ocr"
    assert result[0]["needs_ocr"] is False


def test_extract_pdf_marks_page_as_poor_when_ocr_is_also_poor():
    page = MagicMock()
    page.get_text.return_value = ""

    pdf = MagicMock()
    pdf.__enter__.return_value = [page]
    pdf.__exit__.return_value = False

    with patch.object(pdf_extractor.pymupdf, "open", return_value=pdf):
        with patch.object(
            pdf_extractor,
            "extract_page_with_ocr",
            return_value="Still too short",
        ):
            result = pdf_extractor.extract_pdf("sample.pdf")

    assert result[0]["extraction_method"] == "ocr"
    assert result[0]["quality"] == "poor"
    assert result[0]["needs_ocr"] is True


def test_extract_pdf_processes_multiple_pages_in_order():
    first_page = MagicMock()
    first_page.get_text.return_value = (
        "This is the first sufficiently long extracted PDF page."
    )

    second_page = MagicMock()
    second_page.get_text.return_value = (
        "This is the second sufficiently long extracted PDF page."
    )

    pdf = MagicMock()
    pdf.__enter__.return_value = [first_page, second_page]
    pdf.__exit__.return_value = False

    with patch.object(pdf_extractor.pymupdf, "open", return_value=pdf):
        result = pdf_extractor.extract_pdf("sample.pdf")

    assert len(result) == 2
    assert result[0]["page_number"] == 1
    assert result[1]["page_number"] == 2
    assert result[0]["text"].startswith("This is the first")
    assert result[1]["text"].startswith("This is the second")


def test_extract_pdf_wraps_open_error():
    with patch.object(
        pdf_extractor.pymupdf,
        "open",
        side_effect=RuntimeError("Invalid PDF"),
    ):
        with pytest.raises(
            pdf_extractor.PDFExtractionError,
            match="Could not extract PDF text",
        ) as error:
            pdf_extractor.extract_pdf("invalid.pdf")

    assert isinstance(error.value.__cause__, RuntimeError)


def test_extract_page_with_ocr_uses_expected_language():
    page = MagicMock()
    pixmap = MagicMock()
    pixmap.tobytes.return_value = b"fake image bytes"
    page.get_pixmap.return_value = pixmap

    mock_image = MagicMock()

    with (
        patch.object(pdf_extractor.Image, "open", return_value=mock_image),
        patch.object(
            pdf_extractor.pytesseract,
            "image_to_string",
            return_value="  Extracted OCR text  ",
        ) as mock_tesseract,
    ):
        result = pdf_extractor.extract_page_with_ocr(page)

    page.get_pixmap.assert_called_once()
    mock_tesseract.assert_called_once_with(
        mock_image,
        lang="eng+deu",
        config=pdf_extractor.TESSERACT_CONFIG,
    )

    assert result == "Extracted OCR text"
