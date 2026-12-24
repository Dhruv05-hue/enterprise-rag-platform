
from app.ingestion.chunking_service import group_headings_with_content


def test_heading_is_grouped_with_its_content():

    text = """1. Introduction

This handbook explains company policies.
"""

    groups = group_headings_with_content(text)

    assert len(groups) == 1
    assert "1. Introduction" in groups[0]
    assert "This handbook explains company policies." in groups[0]


def test_parent_heading_is_attached_to_first_subsection():

    text = """2. Working Hours

2.1 Standard Schedule

Employees work Monday to Friday.
"""

    groups = group_headings_with_content(text)

    assert len(groups) == 1
    assert "2. Working Hours" in groups[0]
    assert "2.1 Standard Schedule" in groups[0]
    assert "Employees work Monday to Friday." in groups[0]


def test_separate_parent_sections_remain_separate():

    text = """1. Introduction

This is the introduction.

2. Working Hours

Employees follow a hybrid schedule.
"""

    groups = group_headings_with_content(text)

    assert len(groups) == 2

    assert "1. Introduction" in groups[0]
    assert "This is the introduction." in groups[0]

    assert "2. Working Hours" in groups[1]
    assert "Employees follow a hybrid schedule." in groups[1]


def test_empty_input_returns_empty_list():

    groups = group_headings_with_content("")

    assert groups == []


def test_normal_text_without_headings_is_grouped():

    text = """Artificial intelligence is transforming businesses.

Machine learning helps organizations automate tasks.
"""

    groups = group_headings_with_content(text)

    assert len(groups) == 1
    assert "Artificial intelligence" in groups[0]
    assert "Machine learning" in groups[0]


def test_heading_without_content_is_preserved():

    text = "1. Introduction"

    groups = group_headings_with_content(text)

    assert groups == ["1. Introduction"]
