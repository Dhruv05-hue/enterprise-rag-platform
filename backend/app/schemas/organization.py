
from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator,
    EmailStr,
)


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 2:
            raise ValueError(
                "Organization name must contain at least 2 characters."
            )

        return value


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    is_active: bool


class OrganizationSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    is_active: bool
    created_at: datetime
    role: str


class OrganizationNameUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 2:
            raise ValueError(
                "Organization name must contain at least 2 characters."
            )

        return value


class OrganizationMemberAddRequest(BaseModel):
    email: EmailStr


class OrganizationMemberRoleUpdateRequest(BaseModel):
    role: str = Field(pattern="^(admin|member)$")


class OrganizationMemberResponse(BaseModel):
    user_id: int
    email: str
    role: str


class OrganizationListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    is_active: bool
    role: str
