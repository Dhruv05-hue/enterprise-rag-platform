
from app.ingestion.pdf_extractor import extract_pdf
from app.ingestion.preprocessing_service import preprocess_pages


def process_pdf(pdf_path: str) -> list[dict]:

    # Step 1: Extract text from the PDF
    extracted_pages = extract_pdf(pdf_path)

    # Step 2: Clean and preprocess extracted pages
    processed_pages = preprocess_pages(extracted_pages)

    # Step 3: Return the final processed pages
    return processed_pages
