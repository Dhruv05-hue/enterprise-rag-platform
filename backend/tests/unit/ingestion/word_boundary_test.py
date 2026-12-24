
import pytest

from app.ingestion.chunking_service import (
    recursive_character_chunking,
    get_word_boundary_overlap,
)


SAMPLE_TEXT = """
Artificial intelligence is transforming healthcare.

Machine learning helps computers identify patterns
and make predictions from medical data.

Deep learning supports medical image recognition
and assists healthcare professionals.

Natural language processing helps analyse
medical reports and clinical documentation.
"""


def test_recursive_chunking_generates_chunks():
    chunks = recursive_character_chunking(
        SAMPLE_TEXT,
        chunk_size=100,
        chunk_overlap=25,
    )

    assert len(chunks) > 0


def test_chunks_respect_maximum_size():
    chunks = recursive_character_chunking(
        SAMPLE_TEXT,
        chunk_size=100,
        chunk_overlap=25,
    )

    assert all(len(chunk) <= 100 for chunk in chunks)


def test_chunking_preserves_original_content():
    chunks = recursive_character_chunking(
        SAMPLE_TEXT,
        chunk_size=100,
        chunk_overlap=25,
    )

    combined_text = "\n".join(chunks)

    assert "Artificial intelligence is transforming healthcare." in combined_text
    assert "Machine learning helps computers identify patterns" in combined_text
    assert "medical reports and clinical documentation." in combined_text


def test_empty_input_returns_empty_list():
    chunks = recursive_character_chunking(
        "",
        chunk_size=100,
        chunk_overlap=25,
    )

    assert chunks == []


def test_invalid_chunk_size_raises_error():
    with pytest.raises(ValueError):
        recursive_character_chunking(
            SAMPLE_TEXT,
            chunk_size=0,
            chunk_overlap=25,
        )


def test_invalid_overlap_raises_error():
    with pytest.raises(ValueError):
        recursive_character_chunking(
            SAMPLE_TEXT,
            chunk_size=100,
            chunk_overlap=100,
        )


def test_word_boundary_overlap_does_not_start_inside_word():
    result = get_word_boundary_overlap(
        "one two three four",
        overlap_size=8,
    )

    assert result == "four"
