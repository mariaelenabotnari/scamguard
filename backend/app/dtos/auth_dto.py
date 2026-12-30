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


class CodeChallengeDto(BaseModel):
    """The password was right; the code sent by email is still needed."""

    model_config = ConfigDict(populate_by_name=True)

    challenge_id: str = Field(..., alias="challengeId")
    email: str = Field(..., description="Partly hidden, e.g. m***@example.com")
    expires_in_seconds: int = Field(..., alias="expiresInSeconds")
    resend_in_seconds: int = Field(..., alias="resendInSeconds")


class VerifyCodeInputDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    challenge_id: str = Field(..., alias="challengeId", max_length=100)
    code: str = Field(..., max_length=20)


class ResendCodeInputDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    challenge_id: str = Field(..., alias="challengeId", max_length=100)


class AuthSessionDto(BaseModel):
    """The refresh token is not here: it travels only in an HttpOnly cookie."""

    model_config = ConfigDict(populate_by_name=True)

    access_token: str = Field(..., alias="accessToken")
    user: AuthUserDto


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
