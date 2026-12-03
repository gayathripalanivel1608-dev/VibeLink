from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext

from ..database import get_db
from ..import models
from .email_service import generate_otp, send_otp_email

router = APIRouter(prefix="/auth", tags=["Authentication"])
pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto",
    argon2__type="ID"
)



class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    confirm_password: str
    location: str | None = None
    interests: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm_password do not match")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: str


def hash_value(plain_text: str) -> str:
    return pwd_context.hash(plain_text)


def verify_value(plain_text: str, hashed_text: str) -> bool:
    return pwd_context.verify(plain_text, hashed_text)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_user(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(models.AuthUser).filter(models.AuthUser.email == payload.email)
    )
    existing_auth = result.scalar_one_or_none()
    if existing_auth:
        raise HTTPException(status_code=400, detail="Email already registered")

    # 1. Create profile in users table
    new_user = models.User(
        name=payload.name,
        location=payload.location,
        interests=payload.interests
    )
    db.add(new_user)
    await db.flush()

    # 2. Create credentials in auth_users table
    new_auth_user = models.AuthUser(
        user_id=new_user.id,
        email=payload.email,
        password_hash=hash_value(payload.password)
    )
    db.add(new_auth_user)
    await db.flush()

    # 3. Generate and store hashed OTP in email_otps table
    otp = generate_otp()
    otp_record = models.EmailOTP(
        auth_user_id=new_auth_user.id,
        otp_hash=hash_value(otp),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10)
    )
    db.add(otp_record)
    await db.commit()

    # 4. Send OTP via SMTP
    email_sent = send_otp_email(payload.email, otp)
    if not email_sent:
        raise HTTPException(
            status_code=500,
            detail="User created, but failed to send OTP email"
        )

    return {
        "message": "Registration successful. OTP sent to email.",
        "user_id": str(new_user.id),
        "auth_user_id": str(new_auth_user.id)
    }


@router.post("/verify-otp")
async def verify_otp(payload: VerifyOTPRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(models.AuthUser).filter(models.AuthUser.email == payload.email)
    )
    auth_user = result.scalar_one_or_none()
    if not auth_user:
        raise HTTPException(status_code=404, detail="User not found")

    otp_result = await db.execute(
        select(models.EmailOTP)
        .filter(
            models.EmailOTP.auth_user_id == auth_user.id,
            models.EmailOTP.is_used.is_(False)
        )
        .order_by(models.EmailOTP.created_at.desc())
    )
    otp_record = otp_result.scalars().first()

    if not otp_record:
        raise HTTPException(status_code=400, detail="No active OTP found")

    if otp_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="OTP has expired")

    if otp_record.attempt_count >= 5:
        raise HTTPException(status_code=400, detail="Maximum OTP attempts exceeded")

    if not verify_value(payload.otp, otp_record.otp_hash):
        otp_record.attempt_count += 1
        await db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP")

    otp_record.is_used = True
    auth_user.is_verified = True
    await db.commit()

    return {"message": "Email verified successfully"}


@router.post("/login")
async def login_user(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(models.AuthUser).filter(models.AuthUser.email == payload.email)
    )
    auth_user = result.scalar_one_or_none()

    if not auth_user or not verify_value(payload.password, auth_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not auth_user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    if not auth_user.is_verified:
        raise HTTPException(status_code=403, detail="Please verify your email OTP first")

    return {
        "message": "Login successful",
        "user_id": str(auth_user.user_id),
        "email": auth_user.email
    }
