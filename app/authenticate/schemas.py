from pydantic import BaseModel, EmailStr,Field,model_validator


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


class ProfileResponse(BaseModel):
    user_id: str
    name: str
    email: str
    location: str | None = None
    interests: list[str] = Field(default_factory=list)



class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=150)
    interests: list[str] | None = None

    