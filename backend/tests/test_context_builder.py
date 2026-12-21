from app.retrieval.context_builder import build_context


def main():

    sample_results = [
        {
            "chunk_id": 162,
            "chunk": "Employees receive 25 days of annual leave.",
            "page_number": 6,
            "rerank_score": 8.42
        },
        {
            "chunk_id": 163,
            "chunk": "Employees must submit leave requests 10 days in advance.",
            "page_number": 6,
            "rerank_score": 7.91
        }
    ]

    context = build_context(
        results=sample_results,
        document_id=10
    )

    print(context)


if __name__ == "__main__":
    main()