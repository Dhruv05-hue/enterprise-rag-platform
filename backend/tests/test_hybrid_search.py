
from app.database.session import SessionLocal
from app.retrieval.hybrid_service import hybrid_search
from app.retrieval.context_builder import build_context


def main():

    db = SessionLocal()

    try:
        document_id = 10

        question = "How many annual leave days does an employee receive?"

        print("\nUSER QUESTION:")
        print(question)

        # Step 1: Run hybrid search with reranking
        results = hybrid_search(
            db=db,
            question=question,
            document_id=document_id,
            dense_top_k=10,
            sparse_top_k=10,
            final_top_k=5
        )

        print("\nRETRIEVED RESULTS:")

        if not results:
            print("No relevant chunks found.")
            return

        for index, result in enumerate(results, start=1):
            print(f"\nRank: {index}")
            print(f"Chunk ID: {result['chunk_id']}")
            print(f"Page Number: {result.get('page_number')}")
            print(f"RRF Score: {result.get('rrf_score')}")
            print(f"Rerank Score: {result.get('rerank_score')}")
            print(f"Content: {result['chunk']}")

        # Step 2: Build context from retrieved chunks
        context = build_context(
            results=results,
            document_id=document_id
        )

        print("\n" + "=" * 60)
        print("GENERATED CONTEXT")
        print("=" * 60)

        print(context)

    except Exception as e:
        print("\nERROR:", e)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
