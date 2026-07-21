from pydantic import BaseModel, ConfigDict, Field

from nexus.core.rbac import Role


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    role: Role


class UpdateRoleRequest(BaseModel):
    role: Role
