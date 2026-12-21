from pydantic import BaseModel, Field, ConfigDict


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)

    
class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    is_active: bool



class OrganizationMemberAddRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class OrganizationMemberRoleUpdateRequest(BaseModel):
    role: str = Field(pattern="^(admin|member)$")


class OrganizationMemberResponse(BaseModel):
    user_id: int
    email: str
    role: str
