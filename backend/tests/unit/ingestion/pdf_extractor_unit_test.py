
import pytest

from app.ingestion import pdf_extractor


class FakePage:
    def __init__(self, text=""):
        self.text = text

    def get_text(self, mode, sort=False):
        return self.text


class FakePDF:
    def __init__(self, pages):
        self.pages = pages

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def __iter__(self):
        return iter(self.pages)


def test_good_native_text_does_not_require_ocr(monkeypatch):

    native_text = "Artificial intelligence is transforming modern healthcare systems."

    fake_pdf = FakePDF([
        FakePage(native_text)
    ])

    monkeypatch.setattr(
        pdf_extractor.pymupdf,
        "open",
        lambda path: fake_pdf,
    )

    def unexpected_ocr(*args, **kwargs):
        raise AssertionError("OCR should not be called.")

    monkeypatch.setattr(
        pdf_extractor,
        "extract_page_with_ocr",
        unexpected_ocr,
    )

    results = pdf_extractor.extract_pdf("fake.pdf")

    assert len(results) == 1
    assert results[0]["text"] == native_text
    assert results[0]["extraction_method"] == "native"
    assert results[0]["needs_ocr"] is False


def test_empty_native_text_triggers_ocr(monkeypatch):

    fake_pdf = FakePDF([
        FakePage("")
    ])

    monkeypatch.setattr(
        pdf_extractor.pymupdf,
        "open",
        lambda path: fake_pdf,
    )

    ocr_text = "OCR successfully extracted text from this scanned document."

    monkeypatch.setattr(
        pdf_extractor,
        "extract_page_with_ocr",
        lambda page: ocr_text,
    )

    results = pdf_extractor.extract_pdf("fake.pdf")

    assert results[0]["text"] == ocr_text
    assert results[0]["extraction_method"] == "ocr"
    assert results[0]["quality"] == "good"


def test_poor_native_text_triggers_ocr(monkeypatch):

    fake_pdf = FakePDF([
        FakePage("Short text")
    ])

    monkeypatch.setattr(
        pdf_extractor.pymupdf,
        "open",
        lambda path: fake_pdf,
    )

    ocr_text = "This is sufficiently long text extracted through OCR."

    monkeypatch.setattr(
        pdf_extractor,
        "extract_page_with_ocr",
        lambda page: ocr_text,
    )

    results = pdf_extractor.extract_pdf("fake.pdf")

    assert results[0]["extraction_method"] == "ocr"
    assert results[0]["text"] == ocr_text


def test_poor_ocr_output_is_identified(monkeypatch):

    fake_pdf = FakePDF([
        FakePage("")
    ])

    monkeypatch.setattr(
        pdf_extractor.pymupdf,
        "open",
        lambda path: fake_pdf,
    )

    monkeypatch.setattr(
        pdf_extractor,
        "extract_page_with_ocr",
        lambda page: "Poor",
    )

    results = pdf_extractor.extract_pdf("fake.pdf")

    assert results[0]["extraction_method"] == "ocr"
    assert results[0]["quality"] == "poor"
    assert results[0]["needs_ocr"] is True


def test_multiple_pages_have_correct_metadata(monkeypatch):

    fake_pdf = FakePDF([
        FakePage("This is the first page of a document."),
        FakePage("This is the second page of a document."),
    ])

    monkeypatch.setattr(
        pdf_extractor.pymupdf,
        "open",
        lambda path: fake_pdf,
    )

    results = pdf_extractor.extract_pdf("fake.pdf")

    assert len(results) == 2

    assert results[0]["page_number"] == 1
    assert results[1]["page_number"] == 2

    assert results[0]["extraction_method"] == "native"
    assert results[1]["extraction_method"] == "native"

    assert results[0]["character_count"] == len(results[0]["text"])
    assert results[1]["character_count"] == len(results[1]["text"])


def test_invalid_pdf_raises_extraction_error(monkeypatch):

    def fail_open(path):
        raise RuntimeError("Invalid PDF file")

    monkeypatch.setattr(
        pdf_extractor.pymupdf,
        "open",
        fail_open,
    )

    with pytest.raises(pdf_extractor.PDFExtractionError):
        pdf_extractor.extract_pdf("invalid.pdf")
