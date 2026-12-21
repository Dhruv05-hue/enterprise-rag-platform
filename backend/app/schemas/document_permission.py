
from pydantic import BaseModel, Field, ConfigDict


class DocumentPermissionCreateRequest(BaseModel):
    user_id: int = Field(gt=0)
    permission: str = Field(pattern="^(read|write|manage)$")


class DocumentPermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    document_id: int
    permission: str
    granted_by_user_id: int | None
    revoked_at: str | None



class DocumentPermissionUpdateRequest(BaseModel):
    permission: str = Field(pattern="^(read|write|manage)$")