from pydantic import BaseModel, Field


class RAGQueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        description="Question asked by the user"
    )

    document_id: int = Field(
        ...,
        gt=0,
        description="ID of the document to search"
    )


class CitationResponse(BaseModel):
    document_id: int
    chunk_id: int
    page_number: int | None = None


class RAGQueryResponse(BaseModel):
    answer: str
    citations: list[CitationResponse]
    insufficient_context: bool