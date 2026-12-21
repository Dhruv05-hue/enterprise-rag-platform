
from app.database.session import SessionLocal
from app.ingestion.document_service import generate_and_save_embeddings

db = SessionLocal()

try:
    generated_count = generate_and_save_embeddings(
        db,
        document_id=8
    )

    print("Embeddings generated and saved:", generated_count)

finally:
    db.close()
