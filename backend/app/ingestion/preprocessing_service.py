
from app.ingestion.text_cleaner import clean_extracted_text

from app.ingestion.header_footer_cleaner import (
    find_repeated_lines,
    remove_repeated_lines
)


def preprocess_pages(pages: list[dict]) -> list[dict]:

    cleaned_pages = []

    # Step 1: Clean the extracted text of every page
    for page in pages:

        original_text = page["text"]

        cleaned_text = clean_extracted_text(original_text)

        cleaned_page = {
            **page,
            "original_text": original_text,
            "text": cleaned_text,
            "character_count": len(cleaned_text)
        }

        cleaned_pages.append(cleaned_page)

    # Step 2: Detect repeated headers and footers
    repeated_lines = find_repeated_lines(cleaned_pages)

    # Step 3: Remove detected repeated lines
 
    final_pages = remove_repeated_lines(
        cleaned_pages,
        repeated_lines
    )

    # Step 4: Update metadata after removal
    for page in final_pages:
        page["character_count"] = len(page["text"])

    return final_pages
