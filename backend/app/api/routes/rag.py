
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.database.models import User
from app.api.dependencies import get_current_user

from app.schemas.rag import RAGQueryRequest, RAGQueryResponse
from app.llm.rag_service import generate_rag_answer
from app.security.permission_service import check_document_permission
from app.core.rate_limiter import limiter


router = APIRouter(
    prefix="/rag",
    tags=["RAG"]
)


@router.post("/query", response_model=RAGQueryResponse)
@limiter.limit("10/minute")
def query_rag(
    request: Request,
    request_data: RAGQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Step 1: Check whether the authenticated user
    # has permission to access the requested document.
    has_permission = check_document_permission(
        db=db,
        user_id=current_user.id,
        document_id=request_data.document_id,
        required_permission="read"
    )

    # Step 2: Deny access if permission is not available.
    if not has_permission:
        raise HTTPException(
            status_code=404,
            detail="Document not found or access denied."
        )

    # Step 3: Run the existing RAG pipeline only
    # after authorization succeeds.
    try:
        result = generate_rag_answer(
            db=db,
            question=request_data.question,
            document_id=request_data.document_id,
            user_id=current_user.id
        )
        return result

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your question."
        )
