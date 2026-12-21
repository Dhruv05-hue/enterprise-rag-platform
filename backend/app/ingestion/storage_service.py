
from pathlib import Path
from uuid import uuid4


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# PDF storage directory
STORAGE_DIR = PROJECT_ROOT / "storage" / "documents"


def save_document(file_bytes: bytes) -> str:

    # Ensure storage directory exists
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    # Generate a unique filename
    unique_filename = f"{uuid4().hex}.pdf"

    # Create final and temporary paths
    file_path = STORAGE_DIR / unique_filename
    temporary_path = STORAGE_DIR / f".{unique_filename}.tmp"

    try:
        # Write to temporary file first
        with temporary_path.open("xb") as file:
            file.write(file_bytes)
            file.flush()

        # Atomically rename temporary file to final filename
        temporary_path.replace(file_path)

        # Return relative storage location
        return f"documents/{unique_filename}"

    except Exception:
        # Remove temporary file if writing or rename fails
        temporary_path.unlink(missing_ok=True)

        raise


def delete_document(storage_path: str) -> None:

    # Extract filename from supplied storage path
    filename = Path(storage_path).name

    # Validate filename
    if (
        not filename
        or filename in {".", ".."}
        or not filename.endswith(".pdf")
    ):
        raise ValueError("Invalid document storage path.")

    # Resolve path inside our storage directory
    file_path = (STORAGE_DIR / filename).resolve()

    # Prevent paths outside the storage directory
    if file_path.parent != STORAGE_DIR.resolve():
        raise ValueError("Invalid document storage path.")

    # Delete file if it exists
    if file_path.is_file():
        file_path.unlink()
