from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from ..search.search_constants import ALLOWED_INTERESTS #allowed interest list

class ResendOTPRequest(BaseModel):
    email: EmailStr


class ResendOTPResponse(BaseModel):
    message: str
    expires_in_minutes: int
    resend_cooldown_seconds: int

#forgotpassword
class ForgotPasswordRequest(BaseModel):

    email:EmailStr  

#resetpassword
class ResetPasswordRequest(BaseModel):

    email:EmailStr


    otp: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )

    new_password: str = Field(
        min_length=8,
        max_length=128
    )

    confirm_password: str = Field(
        min_length=8,
        max_length=128
    )

    @model_validator(mode="after")
    def check_passwords_match(self):

        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")

        return self

#Module 2: shared rules for location, interests, coordinates
#Register and Profile-update will both reuse it, so the rules are written once
class ProfileFieldsBase(BaseModel):
    location: str | None = Field(default=None, max_length=150)
    interests: list[str] | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)      # out of range gives 422
    longitude: float | None = Field(default=None, ge=-180, le=180)

    # Trim spaces. "  Chennai " becomes "Chennai". Blank text becomes None.
    @field_validator("location")
    @classmethod
    def clean_location(cls, value):
        if value is None:
            return None
        value = value.strip()
        return value or None

    # Lowercase, check against the allowed list, remove duplicates.
    @field_validator("interests")
    @classmethod
    def clean_interests(cls, values):
        if values is None:
            return None
        cleaned = []
        for item in values:
            item = item.strip().lower()
            if item not in ALLOWED_INTERESTS:
                raise ValueError(
                    f"'{item}' is not allowed. Allowed: {', '.join(ALLOWED_INTERESTS)}"
                )
            if item not in cleaned:
                cleaned.append(item)
        return cleaned

    # Round to 2 decimals. 13.0827 becomes 13.08.
    @field_validator("latitude", "longitude")
    @classmethod
    def round_coordinate(cls, value):
        return None if value is None else round(value, 2)

    # Both coordinates or neither.
    @model_validator(mode="after")
    def coordinates_together(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be sent together")
        return self
    
class ProfileResponse(BaseModel):
    user_id: str
    name: str
    email: str
    location: str | None = None
    interests: list[str] = Field(default_factory=list)
    latitude: float | None = None      
    longitude: float | None = None     


class ProfileUpdateRequest(ProfileFieldsBase): # CHANGED: inherits the Module 2 rules
    model_config = ConfigDict(extra="forbid")     # reject fields that are not allowed
    name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=150)
    interests: list[str] | None = None
    
    