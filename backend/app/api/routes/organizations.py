
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.dependencies import get_db
from app.database.models import User, OrganizationMembership

from app.ingestion.organization_service import (
    create_organization,
    list_user_organizations,
    get_organization_settings,
    update_organization_name,
    deactivate_organization,
)

from app.ingestion.organization_membership_service import (
    add_organization_member,
    list_organization_members,
    update_organization_member_role,
    remove_organization_member,
)

from app.schemas.organization import (
    OrganizationCreateRequest,
    OrganizationResponse,
    OrganizationListItemResponse,
    OrganizationSettingsResponse,
    OrganizationNameUpdateRequest,
    OrganizationMemberAddRequest,
    OrganizationMemberRoleUpdateRequest,
    OrganizationMemberResponse,
)

from app.schemas.audit import AuditLogListResponse

from app.security.audit_service import log_audit_event
from app.security.audit_query_service import get_organization_audit_logs
from app.security.audit_events import AuditEvents

from app.security.organization_permission_service import (
    get_organization_role,
    can_manage_organization_members,
)


router = APIRouter(
    prefix="/organizations",
    tags=["Organizations"],
)


# ============================================================
# LIST USER ORGANIZATIONS
# ============================================================

@router.get(
    "/",
    response_model=list[OrganizationListItemResponse],
)
def list_user_organizations_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_user_organizations(
        db=db,
        user_id=current_user.id,
    )


# ============================================================
# CREATE ORGANIZATION
# ============================================================

@router.post(
    "/",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_organization_endpoint(
    request: OrganizationCreateRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        organization = create_organization(
            db=db,
            name=request.name,
            creator_user_id=current_user.id,
        )

        log_audit_event(
            db=db,
            action=AuditEvents.ORGANIZATION_CREATED,
            user_id=current_user.id,
            organization_id=organization.id,
            resource_type="organization",
            resource_id=str(organization.id),
            details={
                "organization_name": organization.name,
                "organization_slug": organization.slug,
                "message": "Organization created successfully",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        db.commit()

        return organization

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
            detail="Organization creation conflicted with an existing record.",
        ) from error


# ============================================================
# ORGANIZATION SETTINGS - VIEW
# ============================================================

@router.get(
    "/{organization_id}/settings",
    response_model=OrganizationSettingsResponse,
)
def get_organization_settings_endpoint(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_organization_settings(
            db=db,
            organization_id=organization_id,
            user_id=current_user.id,
        )

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


# ============================================================
# ORGANIZATION SETTINGS - UPDATE NAME
# OWNER ONLY
# ============================================================

@router.patch(
    "/{organization_id}/settings",
    response_model=OrganizationSettingsResponse,
)
def update_organization_settings_endpoint(
    organization_id: int,
    request: OrganizationNameUpdateRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role = get_organization_role(
        db=db,
        user_id=current_user.id,
        organization_id=organization_id,
    )

    if role != "owner":
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    try:
        organization = update_organization_name(
            db=db,
            organization_id=organization_id,
            name=request.name,
        )

        log_audit_event(
            db=db,
            action=AuditEvents.ORGANIZATION_NAME_UPDATED,
            user_id=current_user.id,
            organization_id=organization_id,
            resource_type="organization",
            resource_id=str(organization_id),
            details={
                "new_name": organization.name,
                "message": "Organization name updated successfully",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        db.commit()

        return get_organization_settings(
            db=db,
            organization_id=organization_id,
            user_id=current_user.id,
        )

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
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
            detail="Unable to update organization.",
        ) from error


# ============================================================
# ORGANIZATION SETTINGS - DEACTIVATE
# OWNER ONLY
# ============================================================

@router.delete(
    "/{organization_id}",
)
def deactivate_organization_endpoint(
    organization_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role = get_organization_role(
        db=db,
        user_id=current_user.id,
        organization_id=organization_id,
    )

    if role != "owner":
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    try:
        organization = deactivate_organization(
            db=db,
            organization_id=organization_id,
        )

        log_audit_event(
            db=db,
            action=AuditEvents.ORGANIZATION_DEACTIVATED,
            user_id=current_user.id,
            organization_id=organization_id,
            resource_type="organization",
            resource_id=str(organization_id),
            details={
                "organization_name": organization.name,
                "message": "Organization deactivated successfully",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        db.commit()

        return {
            "message": "Organization deactivated successfully.",
            "organization_id": organization_id,
            "is_active": False,
        }

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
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
            detail="Unable to deactivate organization.",
        ) from error


# ============================================================
# ADD ORGANIZATION MEMBER
# ============================================================

@router.post("/{organization_id}/members", status_code=201)
def add_member_endpoint(
    organization_id: int,
    request: OrganizationMemberAddRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not can_manage_organization_members(
        db, current_user.id, organization_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    try:
        membership = add_organization_member(
            db=db,
            organization_id=organization_id,
            email=request.email,
            actor_user_id=current_user.id,
            role="member",
        )

        log_audit_event(
            db=db,
            action=AuditEvents.ORGANIZATION_MEMBER_ADDED,
            user_id=current_user.id,
            organization_id=membership.organization_id,
            resource_type="organization_membership",
            resource_id=str(membership.user_id),
            details={
                "target_user_id": membership.user_id,
                "target_email": request.email,
                "assigned_role": membership.role,
                "message": "Organization member added successfully",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        db.commit()

        return {
            "message": "Member added successfully",
            "user_id": membership.user_id,
            "organization_id": membership.organization_id,
            "role": membership.role,
        }

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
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
            detail="Membership already exists.",
        ) from error

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to add organization member.",
        ) from error


# ============================================================
# LIST ORGANIZATION MEMBERS
# ============================================================

@router.get(
    "/{organization_id}/members",
    response_model=list[OrganizationMemberResponse],
)
def get_members_endpoint(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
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

    return list_organization_members(
        db=db,
        organization_id=organization_id,
    )


# ============================================================
# UPDATE ORGANIZATION MEMBER ROLE
# ============================================================

@router.patch("/{organization_id}/members/{user_id}")
def update_member_role_endpoint(
    organization_id: int,
    user_id: int,
    request: OrganizationMemberRoleUpdateRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not can_manage_organization_members(
        db, current_user.id, organization_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    try:
        existing_membership = (
            db.query(OrganizationMembership)
            .filter(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == user_id,
            )
            .first()
        )

        if existing_membership is None:
            raise LookupError("Organization membership not found.")

        old_role = existing_membership.role

        membership = update_organization_member_role(
            db=db,
            organization_id=organization_id,
            user_id=user_id,
            new_role=request.role,
            actor_user_id=current_user.id,
        )

        log_audit_event(
            db=db,
            action=AuditEvents.ORGANIZATION_MEMBER_ROLE_UPDATED,
            user_id=current_user.id,
            organization_id=organization_id,
            resource_type="organization_membership",
            resource_id=str(user_id),
            details={
                "target_user_id": user_id,
                "old_role": old_role,
                "new_role": membership.role,
                "message": "Organization member role updated successfully",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        db.commit()

        return {
            "message": "Member role updated successfully",
            "user_id": membership.user_id,
            "role": membership.role,
        }

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=403,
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
            detail="Unable to update organization member role.",
        ) from error

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update organization member role.",
        ) from error


# ============================================================
# REMOVE ORGANIZATION MEMBER
# ============================================================

@router.delete("/{organization_id}/members/{user_id}")
def remove_member_endpoint(
    organization_id: int,
    user_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not can_manage_organization_members(
        db, current_user.id, organization_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    try:
        existing_membership = (
            db.query(OrganizationMembership)
            .filter(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == user_id,
            )
            .first()
        )

        if existing_membership is None:
            raise LookupError("Organization membership not found.")

        removed_role = existing_membership.role

        remove_organization_member(
            db=db,
            organization_id=organization_id,
            user_id=user_id,
            actor_user_id=current_user.id,
        )

        log_audit_event(
            db=db,
            action=AuditEvents.ORGANIZATION_MEMBER_REMOVED,
            user_id=current_user.id,
            organization_id=organization_id,
            resource_type="organization_membership",
            resource_id=str(user_id),
            details={
                "target_user_id": user_id,
                "removed_role": removed_role,
                "message": "Organization member removed successfully",
            },
            ip_address=(
                http_request.client.host
                if http_request.client else None
            ),
        )

        db.commit()

        return {
            "message": "Member removed successfully",
            "user_id": user_id,
        }

    except LookupError as error:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=403,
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
            detail="Unable to remove organization member.",
        ) from error

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to remove organization member.",
        ) from error


# ============================================================
# ORGANIZATION AUDIT LOGS
# ============================================================

@router.get(
    "/{organization_id}/audit-logs",
    response_model=AuditLogListResponse,
)
def get_organization_audit_logs_endpoint(
    organization_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    action: str | None = None,
    user_id: int | None = Query(default=None, gt=0),
    document_id: int | None = Query(default=None, gt=0),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role = get_organization_role(
        db=db,
        user_id=current_user.id,
        organization_id=organization_id,
    )

    if role not in ["owner", "admin"]:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or access denied.",
        )

    try:
        return get_organization_audit_logs(
            db=db,
            organization_id=organization_id,
            skip=skip,
            limit=limit,
            action=action,
            user_id=user_id,
            document_id=document_id,
            start_date=start_date,
            end_date=end_date,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error
