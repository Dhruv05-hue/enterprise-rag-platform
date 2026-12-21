from app.schemas.rag import (
    RAGQueryRequest,
    RAGQueryResponse
)


# Test 1: Valid request
request = RAGQueryRequest(
    question="How many annual leave days does an employee receive?",
    document_id=10
)

print("VALID REQUEST:")
print(request.model_dump())


# Test 2: Valid response
response = RAGQueryResponse(
    answer="An employee receives 25 paid annual-leave days.",
    citations=[
        {
            "document_id": 10,
            "chunk_id": 162,
            "page_number": 6
        }
    ],
    insufficient_context=False
)

print("\nVALID RESPONSE:")
print(response.model_dump())


# Test 3: Invalid document ID
try:
    RAGQueryRequest(
        question="What is the leave policy?",
        document_id=-10
    )
except Exception as error:
    print("\nINVALID REQUEST REJECTED:")
    print(error)