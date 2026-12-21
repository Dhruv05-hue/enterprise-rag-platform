from pathlib import Path

from app.ingestion.storage_service import (
    save_document,
    delete_document,
    STORAGE_DIR
)

# Simulated PDF content for testing
pdf_content = b"%PDF-1.4\nStorage service test"

# Save the file
storage_path = save_document(pdf_content)

print("File saved successfully!")
print("Storage path:", storage_path)

# Verify the file exists
filename = Path(storage_path).name
saved_file = STORAGE_DIR / filename

print("File exists:", saved_file.is_file())

# Delete the file
delete_document(storage_path)

print("File deleted successfully!")
print("File exists after deletion:", saved_file.exists())