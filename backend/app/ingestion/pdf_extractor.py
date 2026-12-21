import pytesseract
from PIL import Image
import io
from pathlib import Path
import pymupdf


class PDFExtractionError(Exception):
    """Raised when a PDF cannot be processed."""
    pass


def assess_page_quality(text: str) -> dict:
    cleaned_text = text.strip()

    if not cleaned_text:
        return {
            "quality": "empty",
            "needs_ocr": True,
            "character_count": 0
        }

    character_count = len(cleaned_text)

    replacement_count = cleaned_text.count("\ufffd")
    replacement_ratio = replacement_count / character_count

    if character_count < 30 or replacement_ratio > 0.05:
        return {
            "quality": "poor",
            "needs_ocr": True,
            "character_count": character_count
        }

    return {
        "quality": "good",
        "needs_ocr": False,
        "character_count": character_count
    }


def extract_page_with_ocr(page, language="eng+deu"):
    pix = page.get_pixmap(
        matrix=pymupdf.Matrix(2, 2),
        alpha=False
    )

    image_bytes = pix.tobytes("png")
    image = Image.open(io.BytesIO(image_bytes))

    text = pytesseract.image_to_string(
        image,
        lang=language
    )

    return text.strip()



import pymupdf

def extract_pdf(pdf_path: str) -> list[dict]:
    extracted_pages = []

    try:
        with pymupdf.open(pdf_path) as pdf:
            for page_number, page in enumerate(pdf, start=1):

                # First attempt: native PDF text extraction
                native_text = page.get_text("text", sort=True).strip()

                # Assess the extracted text
                quality = assess_page_quality(native_text)

                # Decide whether OCR is required
                if quality["needs_ocr"]:
                    text = extract_page_with_ocr(page)

                    extraction_method = "ocr"

                    # Assess OCR output too
                    final_quality = assess_page_quality(text)

                else:
                    text = native_text
                    extraction_method = "native"
                    final_quality = quality

                extracted_pages.append({
                    "page_number": page_number,
                    "text": text,
                    "extraction_method": extraction_method,
                    "quality": final_quality["quality"],
                    "needs_ocr": final_quality["needs_ocr"],
                    "character_count": len(text)
                })

        return extracted_pages


    except Exception as exc:
        raise PDFExtractionError(
            f"Could not extract PDF text: {exc}"
        ) from exc
