from uuid import uuid4
from pathlib import Path
from fastapi import Request
from app.security.audit_service import log_audit_event
from app.security.audit_events import AuditEvents
from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends,
)
from app.core.rate_limiter import limiter
import logging
from fastapi.responses import FileResponse

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.dependencies import get_db
from app.database.models import (
    Document,
    User,
    Organization,
    OrganizationMembership,
    DocumentStorageCleanup,
)

from app.api.dependencies import get_current_user

from app.security.authorization_query import (
    get_authorized_document_condition,
)

from app.security.document_permission_service import (
    grant_document_permission,
    list_document_permissions,
    update_document_permission,
    revoke_document_permission,
)

from app.database.models.document_permission import DocumentPermission

from app.schemas.document_permission import (
    DocumentPermissionCreateRequest,
    DocumentPermissionUpdateRequest,
)

from app.ingestion.document_service import (
    create_document,
    update_document_status,
    DuplicateDocumentError,
)

from app.ingestion.document_pipeline import process_pdf

from app.ingestion.storage_service import (
    STORAGE_DIR,
    delete_document,
)

from app.database.models import IngestionJob

from app.core.queue import document_ingestion_queue

from rq import Retry

from app.workers.document_worker import (
    process_document,
    mark_document_ingestion_failed,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


# ============================================================
# DOCUMENT UPLOAD
# ============================================================



@router.post("/upload", status_code=202)
@limiter.limit("5/minute")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # --------------------------------------------------
    # STEP 1: Validate filename
    # --------------------------------------------------

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    # --------------------------------------------------
    # STEP 2: Read and validate file
    # --------------------------------------------------

    file_bytes = await file.read(MAX_FILE_SIZE + 1)

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit."
        )

    if not file_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file."
        )

    document_storage_path = None
    database_committed = False

    try:

        # --------------------------------------------------
        # STEP 3: Create document and save physical PDF
        # --------------------------------------------------

        document = create_document(
            db=db,
            filename=file.filename,
            file_bytes=file_bytes,
            owner_user_id=current_user.id
        )

        document_storage_path = document.storage_path

        # --------------------------------------------------
        # STEP 4: Mark document as queued
        # --------------------------------------------------

        update_document_status(
            db=db,
            document=document,
            status="queued"
        )

        # --------------------------------------------------
        # STEP 5: Create persistent ingestion job
        # --------------------------------------------------

        # Generate the RQ job ID before committing PostgreSQL.
        rq_job_id = str(uuid4())

        ingestion_job = IngestionJob(
            document_id=document.id,
            rq_job_id=rq_job_id,
            status="queued",
            attempts=0
        )

        db.add(ingestion_job)
        db.flush()

        document_id = document.id
        ingestion_job_id = ingestion_job.id
        # --------------------------------------------------
        # STEP 6: Record upload audit event
        # --------------------------------------------------

        log_audit_event(
            db=db,
            action=AuditEvents.DOCUMENT_UPLOADED,
            user_id=current_user.id,
            organization_id=document.organization_id,
            document_id=document.id,
            resource_type="document",
            resource_id=str(document.id),
            details={
                "filename": document.filename,
                "file_size": document.file_size,
                "sha256": document.sha256,
                "status": "queued",
                "message": "Document uploaded and ingestion queued"
            },
            ip_address=(
                request.client.host if request.client else None
            )
        )

        # --------------------------------------------------
        # STEP 7: Commit PostgreSQL transaction
        # --------------------------------------------------

        db.commit()
        database_committed = True

        # --------------------------------------------------
        # STEP 8: Enqueue background job in Redis
        # --------------------------------------------------

        try:

            rq_job = document_ingestion_queue.enqueue(
                process_document,
                document_id,
                job_id=rq_job_id,
                retry=Retry(
                    max=3,
                    interval=[10, 30, 60]
                ),
                on_failure=mark_document_ingestion_failed,
                job_timeout=1800
            )

            logger.info(
                "Document ingestion queued | document_id=%s | rq_job_id=%s",
                document_id,
                rq_job.id
            )

            return {
                "message": "Document uploaded and ingestion queued successfully.",
                "document_id": document_id,
                "ingestion_job_id": ingestion_job_id,
                "rq_job_id": rq_job.id,
                "filename": file.filename,
                "status": "queued",
                "queue_status": "dispatched"
            }

        except Exception:

            # PostgreSQL has already committed.
            # Do not delete the document or roll back its record.
            # It remains queued for later recovery.

            logger.exception(
                "Redis enqueue failed | document_id=%s",
                document_id
            )

            return {
                "message": (
                    "Document uploaded successfully. "
                    "Background processing is awaiting queue dispatch."
                ),
                "document_id": document_id,
                "ingestion_job_id": ingestion_job_id,
                "rq_job_id": rq_job_id,
                "filename": file.filename,
                "status": "queued",
                "queue_status": "pending_dispatch"
            }

    except DuplicateDocumentError as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded."
        ) from error

    except Exception as error:

        db.rollback()

        # Only delete the physical file if the database
        # transaction was not committed.

        if document_storage_path and not database_committed:

            try:
                delete_document(document_storage_path)

            except Exception:
                logger.exception(
                    "Failed to remove uploaded file after database failure."
                )

        logger.exception("Document upload failed")

        raise HTTPException(
            status_code=500,
            detail="Document upload failed."
        ) from error



# ============================================================
# LIST AUTHORIZED DOCUMENTS
# ============================================================

@router.get("/")
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    authorized_document = get_authorized_document_condition(
        user_id=current_user.id,
        required_permission="read",
    )

    statement = (
        select(Document)
        .where(authorized_document)
        .order_by(Document.created_at.desc())
    )

    documents = db.scalars(statement).all()

    return {
        "total_documents": len(documents),
        "documents": [
            {
                "id": document.id,
                "filename": document.filename,
                "ownership_type": document.ownership_type,
                "access_scope": document.access_scope,
                "status": document.status,
                "file_size": document.file_size,
                "created_at": document.created_at,
            }
            for document in documents
        ],
    }


# ============================================================
# GET DOCUMENT DETAILS
# ============================================================

@router.get("/{document_id}")
def get_document_details(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    document = get_authorized_document(
        db=db,
        document_id=document_id,
        user_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found or access denied.",
        )

    return {
        "id": document.id,
        "filename": document.filename,
        "sha256": document.sha256,
        "file_size": document.file_size,
        "ownership_type": document.ownership_type,
        "owner_user_id": document.owner_user_id,
        "organization_id": document.organization_id,
        "access_scope": document.access_scope,
        "status": document.status,
        "created_at": document.created_at,
    }



@router.get("/{document_id}/ingestion-status")
def get_ingestion_status(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Step 1: Check whether the user can access this document.
    document = get_authorized_document(
        db=db,
        document_id=document_id,
        user_id=current_user.id,
        required_permission="read",
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    # Step 2: Find the ingestion job associated with the document.
    ingestion_job = db.scalars(
        select(IngestionJob).where(
            IngestionJob.document_id == document_id
        )
    ).first()

    if ingestion_job is None:
        raise HTTPException(
            status_code=404,
            detail="Ingestion job not found",
        )

    # Step 3: Return the ingestion status.
    return {
        "document_id": document.id,
        "filename": document.filename,
        "ingestion_job_id": ingestion_job.id,
        "status": ingestion_job.status,
        "attempts": ingestion_job.attempts,
        "error_message": ingestion_job.error_message,
        "created_at": ingestion_job.created_at,
        "started_at": ingestion_job.started_at,
        "completed_at": ingestion_job.completed_at,
        "updated_at": ingestion_job.updated_at,
    }



# ============================================================
# DOWNLOAD DOCUMENT
# ============================================================

@router.get("/{document_id}/download")
def download_document(
    document_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = get_authorized_document(
        db=db,
        document_id=document_id,
        user_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found or access denied.",
        )

    if not document.storage_path:
        raise HTTPException(
            status_code=404,
            detail="Original document file is unavailable.",
        )

    pdf_path = STORAGE_DIR / Path(document.storage_path).name

    if not pdf_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Original document file is unavailable.",
        )

    log_audit_event(
    db=db,
    action=AuditEvents.DOCUMENT_DOWNLOADED,
    user_id=current_user.id,
    organization_id=document.organization_id,
    document_id=document.id,
    resource_type="document",
    resource_id=str(document.id),
    details={
        "filename": document.filename,
        "message": "Authorized document download requested"
    },
    ip_address=request.client.host if request.client else None
    )

    db.commit()

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=document.filename,
    )


# ============================================================
# DELETE DOCUMENT
# ============================================================


@router.delete("/{document_id}")
def delete_document_endpoint(
    document_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    # Step 1: Verify manage permission
    document = get_authorized_document(
        db=db,
        document_id=document_id,
        user_id=current_user.id,
        required_permission="manage"
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found or access denied."
        )

    # Step 2: Preserve document information
    storage_path = document.storage_path
    document_filename = document.filename
    organization_id = document.organization_id
    document_file_size = document.file_size

    try:
        # Step 3: Delete document database record
        db.delete(document)

        # Step 4: Record immutable audit event
        log_audit_event(
            db=db,
            action=AuditEvents.DOCUMENT_DELETED,
            user_id=current_user.id,
            organization_id=organization_id,
            document_id=document_id,
            resource_type="document",
            resource_id=str(document_id),
            details={
                "filename": document_filename,
                "file_size": document_file_size,
                "message": "Document database record deleted"
            },
            ip_address=(
                request.client.host if request.client else None
            )
        )

        # Step 5: Create physical storage cleanup job
        cleanup_job_id = None

        if storage_path:
            cleanup_job = DocumentStorageCleanup(
                storage_path=storage_path,
                status="pending",
                attempts=0
            )

            db.add(cleanup_job)
            db.flush()

            cleanup_job_id = cleanup_job.id

        # Step 6: Commit all database changes together
        db.commit()

    except Exception:
        db.rollback()
        logger.exception("Document deletion failed")
        raise HTTPException(
            status_code=500,
            detail="Document deletion failed."
        )

    return {
        "message": "Document deleted successfully. Physical file cleanup is queued.",
        "document_id": document_id,
        "cleanup_job_id": cleanup_job_id,
        "cleanup_status": (
            "pending" if cleanup_job_id else "not_required"
        )
    }



# ============================================================
# DOCUMENT PERMISSION CANDIDATES
# ============================================================

@router.get("/{document_id}/permission-candidates")
def get_document_permission_candidates(
    document_id: int,
    email: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Step 1: Verify that the requester can manage this document.
    document = get_authorized_document(
        db=db,
        document_id=document_id,
        user_id=current_user.id,
        required_permission="manage",
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found or access denied.",
        )

    # Step 2: Normalize the recipient email.
    normalized_email = email.strip().lower()

    if not normalized_email:
        raise HTTPException(
            status_code=422,
            detail="Recipient email is required.",
        )

    # Step 3: Find an active, verified recipient.
    candidate = db.scalar(
        select(User).where(
            User.email == normalized_email,
            User.is_active.is_(True),
            User.id != current_user.id,
        )
    )

    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="No eligible user found with this email.",
        )

    # Step 4: For organization documents, verify current membership.
    if document.ownership_type == "organization":
        organization_is_active = db.scalar(
            select(Organization.id).where(
                Organization.id == document.organization_id,
                Organization.is_active.is_(True),
            )
        )

        if organization_is_active is None:
            raise HTTPException(
                status_code=404,
                detail="Organization is not active.",
            )

        membership = db.scalar(
            select(OrganizationMembership.id).where(
                OrganizationMembership.user_id == candidate.id,
                OrganizationMembership.organization_id
                == document.organization_id,
            )
        )

        if membership is None:
            raise HTTPException(
                status_code=404,
                detail="User is not a member of this organization.",
            )

    # Step 5: Return only the information needed by the frontend.
    return {
        "id": candidate.id,
        "email": candidate.email,
    }



# ============================================================
# GRANT DOCUMENT PERMISSION
# ============================================================


@router.post(
    "/{document_id}/permissions",
    status_code=201,
)
def grant_document_permission_endpoint(
    document_id: int,
    request: DocumentPermissionCreateRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        # Step 1: Grant permission (flush only, no commit).
        permission_record = grant_document_permission(
            db=db,
            document_id=document_id,
            target_user_id=request.user_id,
            permission=request.permission,
            actor_user_id=current_user.id,
        )

        # Step 2: Retrieve document information.
        document = db.get(Document, document_id)

        # Step 3: Create audit event in the same transaction.
        log_audit_event(
            db=db,
            action=AuditEvents.DOCUMENT_PERMISSION_GRANTED,
            user_id=current_user.id,
            organization_id=(
                document.organization_id if document else None
            ),
            document_id=document_id,
            resource_type="document_permission",
            resource_id=str(permission_record.id),
            details={
                "target_user_id": request.user_id,
                "permission": permission_record.permission,
                "message": "Document permission granted",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        # Refresh before commit so a refresh failure can still be rolled back.
        db.refresh(permission_record)

        # Step 4: Commit permission and audit event together.
        db.commit()

        return {
            "message": "Document permission granted successfully",
            "permission_id": permission_record.id,
            "document_id": permission_record.document_id,
            "user_id": permission_record.user_id,
            "permission": permission_record.permission,
            "granted_by_user_id": permission_record.granted_by_user_id,
            "created_at": permission_record.created_at,
        }

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except PermissionError as error:
        db.rollback()
        raise HTTPException(
            status_code=403,
            detail=str(error),
        ) from error

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An active permission already exists.",
        ) from error

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to grant document permission.",
        ) from error



# ============================================================
# LIST DOCUMENT PERMISSIONS
# ============================================================

@router.get("/{document_id}/permissions")
def get_document_permissions_endpoint(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        permissions = list_document_permissions(
            db=db,
            document_id=document_id,
            actor_user_id=current_user.id,
        )

        return {
            "document_id": document_id,
            "total_permissions": len(permissions),
            "permissions": permissions,
        }

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error),
        ) from error


# ============================================================
# UPDATE DOCUMENT PERMISSION
# ============================================================



@router.patch("/{document_id}/permissions/{user_id}")
def update_document_permission_endpoint(
    document_id: int,
    user_id: int,
    request: DocumentPermissionUpdateRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        # Step 1: Get the current active permission.
        existing_permission = db.scalar(
            select(DocumentPermission).where(
                DocumentPermission.document_id == document_id,
                DocumentPermission.user_id == user_id,
                DocumentPermission.revoked_at.is_(None),
            )
        )

        if existing_permission is None:
            raise LookupError("Active permission not found.")

        old_permission = existing_permission.permission

        # Step 2: Update permission (flush only, no commit).
        permission_record = update_document_permission(
            db=db,
            document_id=document_id,
            target_user_id=user_id,
            new_permission=request.permission,
            actor_user_id=current_user.id,
        )

        # Step 3: Retrieve document information.
        document = db.get(Document, document_id)

        # Step 4: Create audit event in the same transaction.
        log_audit_event(
            db=db,
            action=AuditEvents.DOCUMENT_PERMISSION_UPDATED,
            user_id=current_user.id,
            organization_id=(
                document.organization_id if document else None
            ),
            document_id=document_id,
            resource_type="document_permission",
            resource_id=str(permission_record.id),
            details={
                "target_user_id": user_id,
                "old_permission": old_permission,
                "new_permission": permission_record.permission,
                "message": "Document permission updated",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        # Refresh before commit so a refresh failure can still be rolled back.
        db.refresh(permission_record)

        # Step 5: Commit permission changes and audit event together.
        db.commit()

        return {
            "message": "Document permission updated successfully",
            "document_id": document_id,
            "user_id": user_id,
            "permission_id": permission_record.id,
            "permission": permission_record.permission,
        }

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except PermissionError as error:
        db.rollback()
        raise HTTPException(
            status_code=403,
            detail=str(error),
        ) from error

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update document permission.",
        ) from error

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update document permission.",
        ) from error


# ============================================================
# REVOKE DOCUMENT PERMISSION
# ============================================================



@router.delete("/{document_id}/permissions/{user_id}")
def revoke_document_permission_endpoint(
    document_id: int,
    user_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        # Step 1: Revoke permission (flush only, no commit).
        permission_record = revoke_document_permission(
            db=db,
            document_id=document_id,
            target_user_id=user_id,
            actor_user_id=current_user.id,
        )

        # Step 2: Retrieve document information.
        document = db.get(Document, document_id)

        # Step 3: Create audit event in the same transaction.
        log_audit_event(
            db=db,
            action=AuditEvents.DOCUMENT_PERMISSION_REVOKED,
            user_id=current_user.id,
            organization_id=(
                document.organization_id if document else None
            ),
            document_id=document_id,
            resource_type="document_permission",
            resource_id=str(permission_record.id),
            details={
                "target_user_id": user_id,
                "revoked_permission": permission_record.permission,
                "message": "Document permission revoked",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        # Refresh before commit so a refresh failure can still be rolled back.
        db.refresh(permission_record)

        # Step 4: Commit revocation and audit event together.
        db.commit()

        return {
            "message": "Document permission revoked successfully",
            "document_id": document_id,
            "user_id": user_id,
            "revoked_at": permission_record.revoked_at,
        }

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except PermissionError as error:
        db.rollback()
        raise HTTPException(
            status_code=403,
            detail=str(error),
        ) from error

    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to revoke document permission.",
        ) from error

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to revoke document permission.",
        ) from error



# ============================================================
# AUTHORIZED DOCUMENT HELPER
# ============================================================

def get_authorized_document(
    db: Session,
    document_id: int,
    user_id: int,
    required_permission: str = "read",
) -> Document | None:

    authorized_condition = get_authorized_document_condition(
        user_id=user_id,
        required_permission=required_permission,
    )

    statement = (
        select(Document)
        .where(
            Document.id == document_id,
            authorized_condition,
        )
    )

    return db.scalars(statement).first()
