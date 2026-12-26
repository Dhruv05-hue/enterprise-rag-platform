
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Conversation
from app.security.organization_permission_service import get_organization_role


def create_conversation(
    db: Session,
    user_id: int,
    title: str = "New conversation",
    organization_id: int | None = None,
) -> Conversation:
    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    title = title.strip()

    if not title:
        raise ValueError("Conversation title cannot be empty.")

    if len(title) > 200:
        raise ValueError("Conversation title cannot exceed 200 characters.")

    if organization_id is not None:
        if organization_id <= 0:
            raise ValueError("Invalid organization ID.")

        role = get_organization_role(
            db=db,
            user_id=user_id,
            organization_id=organization_id,
        )

        if role is None:
            raise LookupError("Organization not found or access denied.")

    conversation = Conversation(
        user_id=user_id,
        organization_id=organization_id,
        title=title,
    )

    db.add(conversation)
    db.flush()

    return conversation


def get_authorized_conversation(
    db: Session,
    conversation_id: int,
    user_id: int,
) -> Conversation:
    if conversation_id <= 0 or user_id <= 0:
        raise ValueError("Invalid conversation or user ID.")

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )

    if conversation is None:
        raise LookupError("Conversation not found or access denied.")

    # Organization conversations require current active membership.
    if conversation.organization_id is not None:
        role = get_organization_role(
            db=db,
            user_id=user_id,
            organization_id=conversation.organization_id,
        )

        if role is None:
            raise LookupError("Conversation not found or access denied.")

    return conversation


def list_conversations(
    db: Session,
    user_id: int,
    organization_id: int | None = None,
) -> list[Conversation]:
    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    statement = select(Conversation).where(
        Conversation.user_id == user_id
    )

    if organization_id is not None:
        if organization_id <= 0:
            raise ValueError("Invalid organization ID.")

        role = get_organization_role(
            db=db,
            user_id=user_id,
            organization_id=organization_id,
        )

        if role is None:
            raise LookupError("Organization not found or access denied.")

        statement = statement.where(
            Conversation.organization_id == organization_id
        )
    else:
        statement = statement.where(
            Conversation.organization_id.is_(None)
        )

    return list(
        db.scalars(
            statement.order_by(
                Conversation.updated_at.desc(),
                Conversation.id.desc(),
            )
        ).all()
    )


def rename_conversation(
    db: Session,
    conversation_id: int,
    user_id: int,
    title: str,
) -> Conversation:
    title = title.strip()

    if not title:
        raise ValueError("Conversation title cannot be empty.")

    if len(title) > 200:
        raise ValueError("Conversation title cannot exceed 200 characters.")

    conversation = get_authorized_conversation(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    conversation.title = title

    db.flush()

    return conversation


def delete_conversation(
    db: Session,
    conversation_id: int,
    user_id: int,
) -> None:
    conversation = get_authorized_conversation(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    db.delete(conversation)
    db.flush()
