
from pathlib import Path
from app.ingestion.pdf_extractor import extract_pdf

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PDF_PATH = (
    PROJECT_ROOT
    / "storage"
    / "documents"
    / "fb01765bd8334cd8a4e6af790c2a64f3.pdf"
)

results = extract_pdf(str(PDF_PATH))

for page in results:
    print("\n-----------------------------")
    print("Page:", page["page_number"])
    print("Extraction method:", page["extraction_method"])
    print("Quality:", page["quality"])
    print("Character count:", page["character_count"])
    print("Needs OCR:", page["needs_ocr"])
    print("\nExtracted text:")
    print(page["text"][:500])
