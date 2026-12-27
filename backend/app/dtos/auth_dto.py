"""DTOs for accounts, login sessions, and versioned analysis parameters."""

from pydantic import BaseModel, ConfigDict, Field


class AuthUserDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    email: str
    username: str
    created_at: str = Field(..., alias="createdAt")


class RegisterInputDto(BaseModel):
    email: str
    username: str
    password: str


class LoginInputDto(BaseModel):
    identifier: str = Field(..., description="Email or username")
    password: str


class AuthSessionDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    access_token: str = Field(..., alias="accessToken")
    refresh_token: str = Field(..., alias="refreshToken")
    user: AuthUserDto


class RefreshTokenInputDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    refresh_token: str = Field(..., alias="refreshToken")


class SystemParametersDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    parameter_version: str = Field(..., alias="parameterVersion")
    similarity_threshold: float = Field(..., alias="similarityThreshold")
    time_window_minutes: int = Field(..., alias="timeWindowMinutes")
    collection_interval_minutes: int = Field(..., alias="collectionIntervalMinutes")
    min_cluster_channels: int = Field(..., alias="minClusterChannels")
    updated_at: str = Field(..., alias="updatedAt")
    updated_by: str = Field(..., alias="updatedBy")


class UpdateSystemParametersInputDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    similarity_threshold: float = Field(..., alias="similarityThreshold")
    time_window_minutes: int = Field(..., alias="timeWindowMinutes")
    collection_interval_minutes: int = Field(..., alias="collectionIntervalMinutes")
    min_cluster_channels: int = Field(..., alias="minClusterChannels")
