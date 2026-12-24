
import unicodedata

from app.ingestion.text_cleaner import clean_extracted_text


def test_normalizes_multiple_spaces_and_tabs():
    text = "Artificial     intelligence\t\tis useful."

    result = clean_extracted_text(text)

    assert result == "Artificial intelligence is useful."


def test_normalizes_windows_and_unix_line_endings():
    text = "First line\r\nSecond line\rThird line\nFourth line"

    result = clean_extracted_text(text)

    assert result == (
        "First line\n"
        "Second line\n"
        "Third line\n"
        "Fourth line"
    )


def test_removes_leading_and_trailing_line_spaces():
    text = "   First line   \n   Second line   "

    result = clean_extracted_text(text)

    assert result == "First line\nSecond line"


def test_reduces_excessive_newlines():
    text = "First paragraph\n\n\n\nSecond paragraph"

    result = clean_extracted_text(text)

    assert result == "First paragraph\n\nSecond paragraph"


def test_normalizes_unicode_to_nfc():
    text = "Cafe\u0301"

    result = clean_extracted_text(text)

    assert result == "Café"
    assert unicodedata.is_normalized("NFC", result)


def test_removes_outer_whitespace():
    text = "\n\n  Artificial intelligence  \n\n"

    result = clean_extracted_text(text)

    assert result == "Artificial intelligence"


def test_empty_input_returns_empty_string():
    result = clean_extracted_text("")

    assert result == ""
