
"""
Centralized audit event definitions.

All audit action names should be defined here
to maintain consistent event naming across the platform.
"""


class AuditEvents:

    # Authentication events
    USER_REGISTERED = "auth.user_registered"
    LOGIN_SUCCESS = "auth.login_success"
    LOGIN_FAILED = "auth.login_failed"
    LOGIN_BLOCKED = "auth.login_blocked"

    # Document events
    DOCUMENT_UPLOADED = "document.uploaded"
    DOCUMENT_DOWNLOADED = "document.downloaded"
    DOCUMENT_DELETED = "document.deleted"

    # Document permission events
    DOCUMENT_PERMISSION_GRANTED = "document.permission_granted"
    DOCUMENT_PERMISSION_UPDATED = "document.permission_updated"
    DOCUMENT_PERMISSION_REVOKED = "document.permission_revoked"

    # Organization events
    ORGANIZATION_CREATED = "organization.created"
    ORGANIZATION_MEMBER_ADDED = "organization.member_added"
    ORGANIZATION_MEMBER_ROLE_UPDATED = "organization.member_role_updated"
    ORGANIZATION_MEMBER_REMOVED = "organization.member_removed"
