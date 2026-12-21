from app.database.session import SessionLocal
from app.ingestion.storage_cleanup_service import process_storage_cleanup_jobs

db = SessionLocal()

try:
    result = process_storage_cleanup_jobs(db)
    print("Cleanup result:", result)
finally:
    db.close()