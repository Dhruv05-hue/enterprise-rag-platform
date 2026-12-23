
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool

from app.database.session import SessionLocal
from app.database.models import User, Document
from app.api.dependencies import get_current_user

from app.schemas.rag import RAGQueryRequest, RAGQueryResponse
from app.llm.rag_service import generate_rag_answer
from app.security.permission_service import check_document_permission

from app.core.rate_limiter import limiter
from app.core.redis_client import redis_client

from app.ingestion.cache_service import (
    build_rag_cache_key,
    get_cached_rag_response,
    cache_rag_response,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rag", tags=["RAG"])


# --------------------------------------------------
# Database Helper 1: Authorization and document metadata
# --------------------------------------------------

def get_authorized_document_metadata(
    user_id: int,
    document_id: int
) -> dict | None:

    with SessionLocal() as db:

        has_permission = check_document_permission(
            db=db,
            user_id=user_id,
            document_id=document_id,
            required_permission="read"
        )

        if not has_permission:
            return None

        document = db.get(Document, document_id)

        if document is None:
            return None

        return {
            "id": document.id,
            "sha256": document.sha256,
            "organization_id": document.organization_id,
            "status": document.status
        }


# --------------------------------------------------
# Database Helper 2: RAG execution with its own session
# --------------------------------------------------

def generate_rag_answer_with_session(
    question: str,
    document_id: int,
    user_id: int
) -> dict:

    with SessionLocal() as db:

        return generate_rag_answer(
            db=db,
            question=question,
            document_id=document_id,
            user_id=user_id
        )


# --------------------------------------------------
# RAG Query Endpoint
# --------------------------------------------------

@router.post("/query", response_model=RAGQueryResponse)
@limiter.limit("10/minute")
async def query_rag(
    request: Request,
    request_data: RAGQueryRequest,
    current_user: User = Depends(get_current_user)
):

    try:
        # Step 1: Check authorization and retrieve metadata.
        document = await run_in_threadpool(
            get_authorized_document_metadata,
            user_id=current_user.id,
            document_id=request_data.document_id
        )

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found or access denied."
            )

        cache_key = None

        # Step 2: Check Redis for processed documents.
        if document["status"] == "processed":

            cache_key = build_rag_cache_key(
                question=request_data.question,
                document_id=document["id"],
                document_sha256=document["sha256"],
                user_id=current_user.id,
                organization_id=document["organization_id"]
            )

            cached_response = await get_cached_rag_response(cache_key)

            if cached_response is not None:

                try:
                    validated_response = RAGQueryResponse.model_validate(
                        cached_response
                    )

                    logger.info("RAG cache hit.")

                    return validated_response

                except ValidationError:

                    logger.warning(
                        "Invalid cached RAG response. "
                        "Generating a fresh answer."
                    )

                    try:
                        await redis_client.delete(cache_key)

                    except RedisError:
                        logger.exception(
                            "Failed to delete invalid cached RAG response."
                        )

        # Step 3: Cache miss - execute RAG with a new DB session.
        result = await run_in_threadpool(
            generate_rag_answer_with_session,
            question=request_data.question,
            document_id=request_data.document_id,
            user_id=current_user.id
        )

        validated_result = RAGQueryResponse.model_validate(result)

        # Step 4: Cache successful answers only.
        if (
            cache_key is not None
            and not validated_result.insufficient_context
        ):

            await cache_rag_response(
                cache_key=cache_key,
                response=validated_result.model_dump(),
                ttl_seconds=300
            )

        return validated_result

    except HTTPException:
        raise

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

        logger.exception(
            "RAG query processing failed | user_id=%s | document_id=%s",
            current_user.id,
            request_data.document_id
        )

        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your question."
        )
