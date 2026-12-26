
import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from pydantic import ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import get_current_user
from app.api.routes.rag import generate_rag_answer_with_session
from app.core.rate_limiter import limiter
from app.core.redis_client import redis_client
from app.database.dependencies import get_db
from app.database.models import Document, User
from app.ingestion.cache_service import (
    build_rag_cache_key,
    cache_rag_response,
    get_cached_rag_response,
)
from app.ingestion.conversation_message_service import (
    create_message,
    list_messages,
)
from app.ingestion.conversation_service import (
    create_conversation,
    delete_conversation,
    get_authorized_conversation,
    list_conversations,
    rename_conversation,
)
from app.schemas.conversation import (
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationMessageCreateRequest,
    ConversationRenameRequest,
    ConversationResponse,
    ConversationTurnResponse,
)
from app.schemas.rag import RAGQueryResponse
from app.security.permission_service import check_document_permission


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)


# ============================================================
# CREATE CONVERSATION
# ============================================================

@router.post(
    "/",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation_endpoint(
    request: ConversationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        conversation = create_conversation(
            db=db,
            user_id=current_user.id,
            title=request.title,
            organization_id=request.organization_id,
        )

        db.commit()
        db.refresh(conversation)

        return conversation

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to create conversation.",
        ) from error


# ============================================================
# LIST CONVERSATIONS
# ============================================================

@router.get(
    "/",
    response_model=list[ConversationResponse],
)
def list_conversations_endpoint(
    organization_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_conversations(
            db=db,
            user_id=current_user.id,
            organization_id=organization_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


# ============================================================
# GET CONVERSATION WITH MESSAGES
# ============================================================

@router.get(
    "/{conversation_id}",
    response_model=ConversationDetailResponse,
)
def get_conversation_endpoint(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        conversation = get_authorized_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
        )

        messages = list_messages(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
        )

        return {
            "id": conversation.id,
            "user_id": conversation.user_id,
            "organization_id": conversation.organization_id,
            "title": conversation.title,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
            "messages": messages,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


# ============================================================
# RENAME CONVERSATION
# ============================================================

@router.patch(
    "/{conversation_id}",
    response_model=ConversationResponse,
)
def rename_conversation_endpoint(
    conversation_id: int,
    request: ConversationRenameRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        conversation = rename_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
            title=request.title,
        )

        db.commit()
        db.refresh(conversation)

        return conversation

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to rename conversation.",
        ) from error


# ============================================================
# DELETE CONVERSATION
# ============================================================

@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_200_OK,
)
def delete_conversation_endpoint(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        delete_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
        )

        db.commit()

        return {
            "message": "Conversation deleted successfully.",
            "conversation_id": conversation_id,
        }

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete conversation.",
        ) from error


# ============================================================
# SEND MESSAGE AND GENERATE PERSISTENT RAG RESPONSE
# ============================================================

@router.post(
    "/{conversation_id}/messages",
    response_model=ConversationTurnResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def send_conversation_message_endpoint(
    request: Request,
    conversation_id: int,
    request_data: ConversationMessageCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        # ----------------------------------------------------
        # 1. Authorize the conversation
        # ----------------------------------------------------

        conversation = get_authorized_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
        )

        # ----------------------------------------------------
        # 2. Authorize the selected document
        # ----------------------------------------------------

        document = db.get(Document, request_data.document_id)

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found or access denied.",
            )

        has_permission = check_document_permission(
            db=db,
            user_id=current_user.id,
            document_id=document.id,
            required_permission="read",
        )

        if not has_permission:
            raise HTTPException(
                status_code=404,
                detail="Document not found or access denied.",
            )

        # Organization conversations can only use documents
        # belonging to that same organization.
        if conversation.organization_id is not None:
            if document.organization_id != conversation.organization_id:
                raise HTTPException(
                    status_code=404,
                    detail="Document not found or access denied.",
                )

        # Personal conversations can use personal documents
        # and documents explicitly shared with the user.

        if document.status != "processed":
            raise HTTPException(
                status_code=409,
                detail="The selected document is not ready for questions.",
            )

        # ----------------------------------------------------
        # 3. Build the existing RAG cache key
        # ----------------------------------------------------

        cache_key = build_rag_cache_key(
            question=request_data.question,
            document_id=document.id,
            document_sha256=document.sha256,
            user_id=current_user.id,
            organization_id=document.organization_id,
        )

        rag_result = None

        # ----------------------------------------------------
        # 4. Check Redis cache
        # ----------------------------------------------------

        try:
            cached_response = await get_cached_rag_response(cache_key)

            if cached_response is not None:
                try:
                    rag_result = RAGQueryResponse.model_validate(
                        cached_response
                    )

                    logger.info(
                        "Conversation RAG cache hit | user_id=%s",
                        current_user.id,
                    )

                except ValidationError:
                    logger.warning(
                        "Invalid cached conversation RAG response."
                    )

                    try:
                        await redis_client.delete(cache_key)

                    except RedisError:
                        logger.exception(
                            "Failed to delete invalid conversation cache."
                        )

        except RedisError:
            logger.exception(
                "Conversation RAG cache unavailable; "
                "generating a fresh answer."
            )

        # ----------------------------------------------------
        # 5. Generate answer on cache miss
        # ----------------------------------------------------

        if rag_result is None:
            rag_result_data = await run_in_threadpool(
                generate_rag_answer_with_session,
                question=request_data.question,
                document_id=document.id,
                user_id=current_user.id,
            )

            rag_result = RAGQueryResponse.model_validate(
                rag_result_data
            )

            # Cache successful answers only.
            if not rag_result.insufficient_context:
                try:
                    await cache_rag_response(
                        cache_key=cache_key,
                        response=rag_result.model_dump(),
                        ttl_seconds=300,
                    )

                except RedisError:
                    logger.exception(
                        "Failed to cache conversation RAG response."
                    )

        # ----------------------------------------------------
        # 6. Re-authorize before saving messages
        # ----------------------------------------------------

        conversation = get_authorized_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
        )

        document = db.get(Document, request_data.document_id)

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document access is no longer available.",
            )

        has_permission = check_document_permission(
            db=db,
            user_id=current_user.id,
            document_id=document.id,
            required_permission="read",
        )

        if not has_permission:
            raise HTTPException(
                status_code=404,
                detail="Document access is no longer available.",
            )

        if (
            conversation.organization_id is not None
            and document.organization_id != conversation.organization_id
        ):
            raise HTTPException(
                status_code=404,
                detail="Document access is no longer available.",
            )

        if document.status != "processed":
            raise HTTPException(
                status_code=409,
                detail="The selected document is no longer ready.",
            )

        # ----------------------------------------------------
        # 7. Save user and assistant messages atomically
        # ----------------------------------------------------

        user_message = create_message(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
            role="user",
            content=request_data.question,
            document_id=document.id,
        )

        assistant_message = create_message(
            db=db,
            conversation_id=conversation_id,
            user_id=current_user.id,
            role="assistant",
            content=rag_result.answer,
            citations=[
                citation.model_dump()
                for citation in rag_result.citations
            ],
            document_id=document.id,
        )

        # Both messages are committed together.
        db.commit()

        db.refresh(user_message)
        db.refresh(assistant_message)

        return {
            "user_message": user_message,
            "assistant_message": assistant_message,
        }

    except HTTPException:
        db.rollback()
        raise

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except IntegrityError as error:
        db.rollback()

        logger.exception(
            "Conversation message persistence failed."
        )

        raise HTTPException(
            status_code=409,
            detail="Unable to save conversation messages.",
        ) from error

    except Exception as error:
        db.rollback()

        logger.exception(
            "Conversation message processing failed | "
            "conversation_id=%s | user_id=%s",
            conversation_id,
            current_user.id,
        )

        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your message.",
        ) from error
