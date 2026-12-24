
import pytest

from app.ingestion.chunking_service import (
    recursive_character_chunking,
    split_heading_group,
)


SAMPLE_TEXT = """
2. Working Hours

Northstar Technologies follows a hybrid working model. Employees are expected to coordinate their working schedules with their managers while ensuring that customer requirements and team responsibilities are fulfilled. The company encourages employees to maintain a healthy work-life balance and communicate schedule changes in advance.

2.1 Standard schedule

The standard office schedule is Monday to Friday, from 09:00 to 17:30 local office time, including a 30-minute unpaid lunch break. Full-time employees are expected to complete 40 working hours per week.

3. Leave and Public Holidays

Leave is administered through the PeopleHub portal.
"""


def test_heading_aware_chunking_generates_chunks():

    chunks = recursive_character_chunking(
        text=SAMPLE_TEXT,
        chunk_size=200,
        chunk_overlap=30,
    )

    assert len(chunks) > 0


def test_chunks_respect_maximum_size():

    chunks = recursive_character_chunking(
        text=SAMPLE_TEXT,
        chunk_size=200,
        chunk_overlap=30,
    )

    assert all(len(chunk) <= 200 for chunk in chunks)


def test_parent_heading_is_preserved():

    chunks = recursive_character_chunking(
        text=SAMPLE_TEXT,
        chunk_size=200,
        chunk_overlap=30,
    )

    assert any(
        chunk.startswith("2. Working Hours")
        for chunk in chunks
    )


def test_subsection_heading_is_preserved():

    chunks = recursive_character_chunking(
        text=SAMPLE_TEXT,
        chunk_size=200,
        chunk_overlap=30,
    )

    assert any(
        chunk.startswith("2.1 Standard schedule")
        for chunk in chunks
    )


def test_separate_heading_is_preserved():

    chunks = recursive_character_chunking(
        text=SAMPLE_TEXT,
        chunk_size=200,
        chunk_overlap=30,
    )

    assert any(
        chunk.startswith("3. Leave and Public Holidays")
        for chunk in chunks
    )


def test_empty_heading_group_returns_empty_list():

    chunks = split_heading_group(
        group="   ",
        chunk_size=200,
        chunk_overlap=30,
    )

    assert chunks == []


def test_heading_without_body_is_preserved():

    chunks = split_heading_group(
        group="1. Introduction",
        chunk_size=200,
        chunk_overlap=30,
    )

    assert chunks == ["1. Introduction"]


def test_oversized_heading_raises_error():

    heading = "1. " + ("VeryLongHeading " * 10)

    with pytest.raises(ValueError):
        split_heading_group(
            group=heading + "\n\nSome body content.",
            chunk_size=50,
            chunk_overlap=10,
        )
