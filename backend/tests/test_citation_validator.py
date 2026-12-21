
from app.llm.citation_validator import validate_citations


def main():

    # Actual chunks returned by our retrieval system
    retrieved_results = [
        {
            "chunk_id": 162,
            "chunk": "Employees receive 25 paid annual-leave days.",
            "page_number": 6
        },
        {
            "chunk_id": 163,
            "chunk": "Annual leave must be requested 10 days in advance.",
            "page_number": 6
        }
    ]

    document_id = 10

    # Test citations
    citations = [
        # Valid citation
        {
            "document_id": 10,
            "chunk_id": 162,
            "page_number": 6
        },

        # Invalid chunk ID
        {
            "document_id": 10,
            "chunk_id": 9999,
            "page_number": 6
        },

        # Incorrect document ID
        {
            "document_id": 20,
            "chunk_id": 163,
            "page_number": 6
        },

        # Incorrect page number
        {
            "document_id": 10,
            "chunk_id": 163,
            "page_number": 9
        }
    ]

    valid_citations = validate_citations(
        citations=citations,
        retrieved_results=retrieved_results,
        document_id=document_id
    )

    print("\nVALID CITATIONS:")
    print(valid_citations)

    print("\nVALIDATION SUMMARY:")
    print("Total citations:", len(citations))
    print("Valid citations:", len(valid_citations))
    print("Rejected citations:", len(citations) - len(valid_citations))


if __name__ == "__main__":
    main()
