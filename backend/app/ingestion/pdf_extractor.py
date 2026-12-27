
import io
import logging

import cv2
import numpy as np
import pymupdf
import pytesseract

from PIL import Image


logger = logging.getLogger(__name__)

# OCR configuration selected from our benchmark.
OCR_DPI = 300
DEFAULT_OCR_LANGUAGE = "eng+deu"
TESSERACT_CONFIG = "--oem 3 --psm 3"


class PDFExtractionError(Exception):
    """Raised when a PDF cannot be processed."""
    pass


def assess_page_quality(text: str) -> dict:
    """
    Assess whether extracted page text is sufficiently usable.

    This retains the existing quality-assessment contract.
    OCR confidence-based assessment can be added separately
    after its accuracy and performance are validated.
    """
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


def preprocess_ocr_image(image: Image.Image) -> Image.Image:
    """
    Convert the rendered PDF page to grayscale.

    Grayscale was the best-performing preprocessing
    approach in our final PSM comparison.

    If preprocessing fails, return the original image.
    """
    try:
        rgb_image = np.asarray(image.convert("RGB"))

        grayscale = cv2.cvtColor(
            rgb_image,
            cv2.COLOR_RGB2GRAY
        )

        return Image.fromarray(grayscale)

    except Exception:
        logger.warning(
            "OCR grayscale preprocessing failed. "
            "Using the original rendered image.",
            exc_info=True
        )

        return image


def extract_page_with_ocr(
    page,
    language: str = DEFAULT_OCR_LANGUAGE
) -> str:
    """
    Render a PDF page at 300 DPI and extract text using
    the selected Tesseract configuration.
    """

    render_scale = OCR_DPI / 72

    pix = page.get_pixmap(
        matrix=pymupdf.Matrix(
            render_scale,
            render_scale
        ),
        alpha=False
    )

    image_bytes = pix.tobytes("png")

    image = Image.open(
        io.BytesIO(image_bytes)
    )

    processed_image = preprocess_ocr_image(image)

    text = pytesseract.image_to_string(
        processed_image,
        lang=language,
        config=TESSERACT_CONFIG
    )

    return text.strip()


def extract_pdf(pdf_path: str) -> list[dict]:
    """
    Extract text from a PDF using native extraction first
    and Tesseract OCR when native extraction is insufficient.
    """

    extracted_pages = []

    try:
        with pymupdf.open(pdf_path) as pdf:

            for page_number, page in enumerate(
                pdf,
                start=1
            ):

                # Step 1: Attempt native PDF text extraction.
                native_text = page.get_text(
                    "text",
                    sort=True
                ).strip()

                # Step 2: Assess native extraction quality.
                quality = assess_page_quality(native_text)

                # Step 3: Use OCR only when necessary.
                if quality["needs_ocr"]:

                    text = extract_page_with_ocr(page)

                    extraction_method = "ocr"

                    final_quality = assess_page_quality(text)

                else:

                    text = native_text

                    extraction_method = "native"

                    final_quality = quality

                # Step 4: Preserve the existing result structure.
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
