
from pathlib import Path
from app.ingestion.pdf_extractor import extract_pdf_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PDF_PATH = (
    PROJECT_ROOT
    / "storage"
    / "documents"
    / "fb01765bd8334cd8a4e6af790c2a64f3.pdf"
)

pages = extract_pdf_text(PDF_PATH)

print("PDF extraction successful!")
print("Total pages:", len(pages))

for page in pages:
    print("\n------------------------------")
    print("Page:", page["page_number"])
    print("Contains text:", page["has_text"])
    print("Quality:", page["quality"])
    print("Needs OCR:", page["needs_ocr"])
    print("Characters:", page["character_count"])
    print("Method:", page["extraction_method"])
    print("Extracted text:")
    print(page["text"][:500])
