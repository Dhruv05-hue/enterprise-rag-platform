
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import ConversationMessage
from app.ingestion.conversation_service import get_authorized_conversation


def create_message(
    db: Session,
    conversation_id: int,
    user_id: int,
    role: str,
    content: str,
    citations: list | None = None,
    document_id: int | None = None,
) -> ConversationMessage:

    if role not in {"user", "assistant"}:
        raise ValueError("Invalid message role.")

    if not content or not content.strip():
        raise ValueError("Message content cannot be empty.")

    if document_id is not None and document_id <= 0:
        raise ValueError("Invalid document ID.")

    if citations is not None and not isinstance(citations, list):
        raise ValueError("Citations must be a list.")

    # Verify conversation ownership and organization membership.
    conversation = get_authorized_conversation(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    message = ConversationMessage(
        conversation_id=conversation.id,
        role=role,
        content=content,
        citations=citations,
        document_id=document_id,
    )

    db.add(message)

    # Update conversation activity whenever a message is added.
    conversation.updated_at = func.now()

    db.flush()

    return message


def list_messages(
    db: Session,
    conversation_id: int,
    user_id: int,
) -> list[ConversationMessage]:

    # Never retrieve messages without checking conversation access.
    get_authorized_conversation(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    statement = (
        select(ConversationMessage)
        .where(
            ConversationMessage.conversation_id == conversation_id
        )
        .order_by(
            ConversationMessage.created_at.asc(),
            ConversationMessage.id.asc(),
        )
    )

    return list(db.scalars(statement).all())
