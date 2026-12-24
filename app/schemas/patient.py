from pydantic import BaseModel, ConfigDict, Field, field_validator


class PatientProfileBase(BaseModel):
    """Shared validation rules for patient profile fields."""

    full_name: str = Field(..., min_length=1, max_length=150, examples=["Rahul Sharma"])
    age: int = Field(..., ge=0, le=150, examples=[25])
    gender: str = Field(..., min_length=1, max_length=50, examples=["Male"])
    phone: str = Field(..., min_length=7, max_length=20, examples=["9876543210"])
    address: str = Field(..., min_length=1, max_length=500, examples=["Ahmedabad, Gujarat"])

    @field_validator("full_name", "gender", "phone", "address")
    @classmethod
    def strip_and_validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank")
        return cleaned


class PatientProfileCreate(PatientProfileBase):
    """Request body for creating a patient profile. User ID is never accepted from client."""

    model_config = ConfigDict(extra="forbid")


class PatientProfileUpdate(BaseModel):
    """Request body for updating a patient profile."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=150, examples=["Rahul Sharma"])
    age: int | None = Field(default=None, ge=0, le=150, examples=[26])
    gender: str | None = Field(default=None, min_length=1, max_length=50, examples=["Male"])
    phone: str | None = Field(default=None, min_length=7, max_length=20, examples=["9876543210"])
    address: str | None = Field(default=None, min_length=1, max_length=500, examples=["Surat, Gujarat"])

    @field_validator("full_name", "gender", "phone", "address")
    @classmethod
    def strip_and_validate_non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank")
        return cleaned


class PatientProfile(PatientProfileBase):
    """Patient profile representation returned by the API."""

    id: str
    created_at: str | None = None
    updated_at: str | None = None


class PatientProfileResponse(BaseModel):
    """Standardized response envelope for patient profile endpoints."""

    message: str
    profile: PatientProfile
