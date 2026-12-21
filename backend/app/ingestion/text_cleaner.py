
import re
import unicodedata


def clean_extracted_text(text: str) -> str:
    # Normalize Unicode characters
    text = unicodedata.normalize("NFC", text)

    # Normalize Windows and Unix line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove excessive spaces and tabs
    text = re.sub(r"[ \t]+", " ", text)

    # Remove spaces at the beginning and end of lines
    text = "\n".join(
        line.strip() for line in text.split("\n")
    )

    # Reduce three or more consecutive newlines to two
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
