from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext

from ..database import get_db
from ..import models
from .email_service import generate_otp, send_otp_email
from .otp import resend_otp as resend_otp_service
from .schemas import ResendOTPRequest, ResendOTPResponse
from .status_codes import (
    REGISTER_SUCCESS,
    REGISTER_BAD_REQUEST,
    REGISTER_EMAIL_SEND_FAILED,

    LOGIN_SUCCESS,
    LOGIN_UNAUTHORIZED,
    LOGIN_FORBIDDEN,

    OTP_VERIFY_SUCCESS,
    OTP_RESEND_SUCCESS,
    OTP_USER_NOT_FOUND,
    OTP_BAD_REQUEST,

    MSG_REGISTER_SUCCESS,
    MSG_EMAIL_ALREADY_REGISTERED,
    MSG_REGISTER_EMAIL_FAILED,
    MSG_PASSWORD_MISMATCH,

    MSG_LOGIN_SUCCESS,
    MSG_INVALID_CREDENTIALS,
    MSG_ACCOUNT_DISABLED,
    MSG_EMAIL_NOT_VERIFIED,

    MSG_OTP_USER_NOT_FOUND,
    MSG_OTP_NO_ACTIVE,
    MSG_OTP_EXPIRED,
    MSG_OTP_INVALID,
    MSG_OTP_MAX_ATTEMPTS,
    MSG_OTP_VERIFIED
)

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
            raise ValueError(MSG_PASSWORD_MISMATCH)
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


@router.post("/register", status_code=REGISTER_SUCCESS)
async def register_user(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(models.AuthUser).filter(models.AuthUser.email == payload.email)
    )
    existing_auth = result.scalar_one_or_none()
    if existing_auth:
        raise HTTPException(
        status_code=REGISTER_BAD_REQUEST,
        detail=MSG_EMAIL_ALREADY_REGISTERED
    )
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
            status_code=REGISTER_EMAIL_SEND_FAILED,
            detail=MSG_REGISTER_EMAIL_FAILED
        )

    return {
        "message": MSG_REGISTER_SUCCESS,
        "user_id": str(new_user.id),
        "auth_user_id": str(new_auth_user.id)
    }


@router.post("/verify-otp", status_code=OTP_VERIFY_SUCCESS)
async def verify_otp(payload: VerifyOTPRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(models.AuthUser).filter(models.AuthUser.email == payload.email)
    )
    auth_user = result.scalar_one_or_none()
    if not auth_user:
        raise HTTPException(status_code=OTP_USER_NOT_FOUND, detail=MSG_OTP_USER_NOT_FOUND)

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
        raise HTTPException(status_code=OTP_BAD_REQUEST, detail=MSG_OTP_NO_ACTIVE)

    if otp_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=OTP_BAD_REQUEST, detail=MSG_OTP_EXPIRED)

    if otp_record.attempt_count >= 5:
        raise HTTPException(status_code=OTP_BAD_REQUEST, detail=MSG_OTP_MAX_ATTEMPTS)

    if not verify_value(payload.otp, otp_record.otp_hash):
        otp_record.attempt_count += 1
        await db.commit()
        raise HTTPException(status_code=OTP_BAD_REQUEST, detail=MSG_OTP_INVALID)

    otp_record.is_used = True
    auth_user.is_verified = True
    await db.commit()

    return {"message": MSG_OTP_VERIFIED}


@router.post(
    "/resend-otp",
    status_code=OTP_RESEND_SUCCESS,
    response_model=ResendOTPResponse
)
async def resend_otp_endpoint(
    payload: ResendOTPRequest,
    db: AsyncSession = Depends(get_db)
):
    return await resend_otp_service(
        email=payload.email,
        db=db
    )

@router.post("/login", status_code=LOGIN_SUCCESS)
async def login_user(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(models.AuthUser).filter(models.AuthUser.email == payload.email)
    )
    auth_user = result.scalar_one_or_none()

    if not auth_user or not verify_value(payload.password, auth_user.password_hash):
        raise HTTPException(
            status_code=LOGIN_UNAUTHORIZED,
            detail=MSG_INVALID_CREDENTIALS
        )

    if not auth_user.is_active:
        raise HTTPException(status_code=LOGIN_FORBIDDEN, detail=MSG_ACCOUNT_DISABLED)

    if not auth_user.is_verified:
        raise HTTPException(status_code=LOGIN_FORBIDDEN, detail=MSG_EMAIL_NOT_VERIFIED)

    return {
        "message": MSG_LOGIN_SUCCESS,
        "user_id": str(auth_user.user_id),
        "email": auth_user.email
    }
