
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

    # Email verification events
    EMAIL_VERIFICATION_OTP_SENT = "auth.email_verification_otp_sent"
    EMAIL_VERIFICATION_SUCCESS = "auth.email_verification_success"
    EMAIL_VERIFICATION_FAILED = "auth.email_verification_failed"

    # Password reset events
    PASSWORD_RESET_OTP_SENT = "auth.password_reset_otp_sent"
    PASSWORD_RESET_SUCCESS = "auth.password_reset_success"
    PASSWORD_RESET_FAILED = "auth.password_reset_failed"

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
    ORGANIZATION_NAME_UPDATED = "organization.name_updated"
    ORGANIZATION_DEACTIVATED = "organization.deactivated"
    ORGANIZATION_MEMBER_ADDED = "organization.member_added"
    ORGANIZATION_MEMBER_ROLE_UPDATED = "organization.member_role_updated"
    ORGANIZATION_MEMBER_REMOVED = "organization.member_removed"
