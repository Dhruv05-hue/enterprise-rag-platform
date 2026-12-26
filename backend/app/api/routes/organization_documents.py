
from uuid import uuid4
from pathlib import Path
import logging

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from rq import Retry

from app.api.dependencies import get_current_user
from app.database.dependencies import get_db

from app.database.models import (
    User,
    Document,
    IngestionJob,
)

from app.core.rate_limiter import limiter
from app.core.queue import document_ingestion_queue

from app.ingestion.document_service import (
    create_document,
    update_document_status,
    DuplicateDocumentError,
)

from app.security.organization_permission_service import (
    get_organization_role,
)

from app.security.authorization_query import (
    get_authorized_document_condition,
)

from app.security.audit_service import log_audit_event
from app.security.audit_events import AuditEvents

from app.workers.document_worker import (
    process_document,
    mark_document_ingestion_failed,
)

from app.ingestion.storage_service import delete_document


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/organizations",
    tags=["Organization Documents"],
)

MAX_FILE_SIZE = 10 * 1024 * 1024


# ============================================================
# ORGANIZATION DOCUMENT UPLOAD
# ============================================================

@router.post(
    "/{organization_id}/documents/upload",
    status_code=202,
)
@limiter.limit("5/minute")
async def upload_organization_document(
    organization_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    # --------------------------------------------------
    # STEP 1: Verify organization membership
    # --------------------------------------------------

    role = get_organization_role(
        db=db,
        user_id=current_user.id,
        organization_id=organization_id,
    )

    if role is None:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    # All active organization roles can upload documents.
    # Authorization for reading/managing documents remains
    # controlled by the existing document authorization rules.

    # --------------------------------------------------
    # STEP 2: Validate filename
    # --------------------------------------------------

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    # --------------------------------------------------
    # STEP 3: Read and validate file
    # --------------------------------------------------

    file_bytes = await file.read(MAX_FILE_SIZE + 1)

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit.",
        )

    if not file_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file.",
        )

    document_storage_path = None
    database_committed = False

    try:

        # --------------------------------------------------
        # STEP 4: Create organization-owned document
        # --------------------------------------------------

        document = create_document(
            db=db,
            filename=file.filename,
            file_bytes=file_bytes,
            organization_id=organization_id,
            uploaded_by_user_id=current_user.id,
        )

        document_storage_path = document.storage_path

        # --------------------------------------------------
        # STEP 5: Mark document as queued
        # --------------------------------------------------

        update_document_status(
            db=db,
            document=document,
            status="queued",
        )

        # --------------------------------------------------
        # STEP 6: Create persistent ingestion job
        # --------------------------------------------------

        rq_job_id = str(uuid4())

        ingestion_job = IngestionJob(
            document_id=document.id,
            rq_job_id=rq_job_id,
            status="queued",
            attempts=0,
        )

        db.add(ingestion_job)
        db.flush()

        document_id = document.id
        ingestion_job_id = ingestion_job.id

        # --------------------------------------------------
        # STEP 7: Record audit event
        # --------------------------------------------------

        log_audit_event(
            db=db,
            action=AuditEvents.DOCUMENT_UPLOADED,
            user_id=current_user.id,
            organization_id=organization_id,
            document_id=document.id,
            resource_type="document",
            resource_id=str(document.id),
            details={
                "filename": document.filename,
                "file_size": document.file_size,
                "sha256": document.sha256,
                "status": "queued",
                "ownership_type": "organization",
                "uploaded_by_user_id": current_user.id,
                "message": (
                    "Organization document uploaded "
                    "and ingestion queued"
                ),
            },
            ip_address=(
                request.client.host if request.client else None
            ),
        )

        # --------------------------------------------------
        # STEP 8: Commit PostgreSQL
        # --------------------------------------------------

        db.commit()
        database_committed = True

        # --------------------------------------------------
        # STEP 9: Dispatch background ingestion job
        # --------------------------------------------------

        try:

            rq_job = document_ingestion_queue.enqueue(
                process_document,
                document_id,
                job_id=rq_job_id,
                retry=Retry(
                    max=3,
                    interval=[10, 30, 60],
                ),
                on_failure=mark_document_ingestion_failed,
                job_timeout=1800,
            )

            logger.info(
                "Organization document ingestion queued "
                "| organization_id=%s | document_id=%s | rq_job_id=%s",
                organization_id,
                document_id,
                rq_job.id,
            )

            return {
                "message": (
                    "Organization document uploaded "
                    "and ingestion queued successfully."
                ),
                "organization_id": organization_id,
                "document_id": document_id,
                "ingestion_job_id": ingestion_job_id,
                "rq_job_id": rq_job.id,
                "filename": file.filename,
                "status": "queued",
                "queue_status": "dispatched",
            }

        except Exception:

            logger.exception(
                "Organization document Redis dispatch failed "
                "| organization_id=%s | document_id=%s",
                organization_id,
                document_id,
            )

            return {
                "message": (
                    "Document uploaded successfully. "
                    "Background processing is awaiting queue dispatch."
                ),
                "organization_id": organization_id,
                "document_id": document_id,
                "ingestion_job_id": ingestion_job_id,
                "rq_job_id": rq_job_id,
                "filename": file.filename,
                "status": "queued",
                "queue_status": "pending_dispatch",
            }

    except DuplicateDocumentError as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded to this organization.",
        ) from error

    except Exception as error:

        db.rollback()

        if document_storage_path and not database_committed:
            try:
                delete_document(document_storage_path)

            except Exception:
                logger.exception(
                    "Failed to remove organization document "
                    "after database failure."
                )

        logger.exception(
            "Organization document upload failed "
            "| organization_id=%s",
            organization_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Organization document upload failed.",
        ) from error


# ============================================================
# LIST ORGANIZATION DOCUMENTS
# ============================================================

@router.get("/{organization_id}/documents")
def list_organization_documents(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    # --------------------------------------------------
    # STEP 1: Verify active organization membership
    # --------------------------------------------------

    role = get_organization_role(
        db=db,
        user_id=current_user.id,
        organization_id=organization_id,
    )

    if role is None:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    # --------------------------------------------------
    # STEP 2: Apply existing document authorization
    # --------------------------------------------------

    authorized_document = get_authorized_document_condition(
        user_id=current_user.id,
        required_permission="read",
    )

    statement = (
        select(Document)
        .where(
            Document.organization_id == organization_id,
            Document.ownership_type == "organization",
            authorized_document,
        )
        .order_by(Document.created_at.desc())
    )

    documents = db.scalars(statement).all()

    # --------------------------------------------------
    # STEP 3: Return authorized documents
    # --------------------------------------------------

    return {
        "organization_id": organization_id,
        "total_documents": len(documents),
        "documents": [
            {
                "id": document.id,
                "filename": document.filename,
                "ownership_type": document.ownership_type,
                "access_scope": document.access_scope,
                "status": document.status,
                "file_size": document.file_size,
                "uploaded_by_user_id": document.uploaded_by_user_id,
                "created_at": document.created_at,
            }
            for document in documents
        ],
    }
