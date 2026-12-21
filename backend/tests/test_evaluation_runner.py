from app.database.session import SessionLocal
from app.evaluation.evaluation_runner import run_retrieval_methods
from evaluation_dataset_loader import load_evaluation_dataset



def test_retrieval_runner():

    db = SessionLocal()

    try:
        # Load evaluation dataset
        dataset = load_evaluation_dataset()

        # Select the first evaluation question
        item = dataset[0]

        question = item["question"]
        document_id = item["document_id"]

        print("\nQuestion:", question)
        print("Document ID:", document_id)

        # Execute all retrieval methods
        results = run_retrieval_methods(
            db=db,
            question=question,
            document_id=document_id,
            top_k=5
        )

        # Display retrieved chunk IDs
        for method, chunk_ids in results.items():
            print(f"\n{method.upper()}:")
            print(chunk_ids)

    finally:
        db.close()


if __name__ == "__main__":
    test_retrieval_runner()