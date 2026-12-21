from pydantic import BaseModel, Field, field_validator


class RAGQueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Question asked by the user"
    )

    document_id: int = Field(
        ...,
        gt=0,
        description="ID of the document to search"
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Question cannot contain only whitespace.")

        return value



class CitationResponse(BaseModel):
    document_id: int
    chunk_id: int
    page_number: int | None = None


class RAGQueryResponse(BaseModel):
    answer: str
    citations: list[CitationResponse]
    insufficient_context: bool