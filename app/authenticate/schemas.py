from pydantic import BaseModel, EmailStr


class ResendOTPRequest(BaseModel):
    email: EmailStr


class ResendOTPResponse(BaseModel):
    message: str
    expires_in_minutes: int
    resend_cooldown_seconds: int
