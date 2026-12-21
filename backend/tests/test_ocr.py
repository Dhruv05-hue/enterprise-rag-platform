
from pathlib import Path
import pymupdf

from app.ingestion.pdf_extractor import extract_page_with_ocr

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PDF_PATH = (
    PROJECT_ROOT
    / "storage"
    / "documents"
    / "fb01765bd8334cd8a4e6af790c2a64f3.pdf"
)

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[0]

    extracted_text = extract_page_with_ocr(page)

    print("OCR extraction successful!")
    print("Extracted text:")
    print(extracted_text[:1500])
