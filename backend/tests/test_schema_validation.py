
from pydantic import ValidationError

from app.schemas.rag import RAGQueryRequest
from app.schemas.auth import UserRegisterRequest
from app.schemas.organization import (
    OrganizationCreateRequest,
    OrganizationMemberAddRequest,
)

cases = [
    ("Whitespace RAG question",
     lambda: RAGQueryRequest(question="   ", document_id=1)),

    ("Negative document ID",
     lambda: RAGQueryRequest(question="Hello", document_id=-1)),

    ("Invalid registration email",
     lambda: UserRegisterRequest(
         email="not-an-email",
         password="StrongPassword123!"
     )),

    ("Short password",
     lambda: UserRegisterRequest(
         email="test@example.com",
         password="short"
     )),

    ("Whitespace organization",
     lambda: OrganizationCreateRequest(name="   ")),

    ("Invalid member email",
     lambda: OrganizationMemberAddRequest(email="invalid-email")),
]

for name, test in cases:
    try:
        test()
        print(f"FAILED: {name} was accepted")
    except ValidationError:
        print(f"PASSED: {name} was rejected")
