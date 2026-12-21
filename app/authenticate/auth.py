from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext


from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Security

from sqlalchemy import select, update
from starlette.concurrency import run_in_threadpool
from .schemas import (
    ProfileFieldsBase, 
    ResendOTPRequest,
    ResendOTPResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    ProfileResponse,
    ProfileUpdateRequest
)
from .status_codes import (
    FORGOT_PASSWORD_SUCCESS,
    RESET_PASSWORD_SUCCESS,
    RESET_PASSWORD_BAD_REQUEST,

    MSG_FORGOT_PASSWORD_SUCCESS,
    MSG_RESET_PASSWORD_SUCCESS,
    MSG_RESET_OTP_INVALID,
    MSG_RESET_OTP_MAX_ATTEMPTS
)

from .tokens import create_token_pair, get_valid_token
from ..database import get_db
from ..import models
from .email_service import generate_otp, send_otp_email
from .otp import resend_otp as resend_otp_service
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
    MSG_OTP_VERIFIED,
    MSG_LOGOUT_SUCCESS,
    MSG_TOKEN_REFRESHTOKEN_EXPIRED,
    USER_ACCOUNT_MISSING,
    MSG_REFRESHTOKEN_SUCCESS
)



router = APIRouter(prefix="/auth", tags=["Authentication"])
pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto",
    argon2__type="ID"
)


bearer_scheme = HTTPBearer()



class RegisterRequest(ProfileFieldsBase):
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

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
    db: AsyncSession = Depends(get_db)
):
    access_token = credentials.credentials

    token_record = await get_valid_token(
        access_token,
        "access",
        db
    )

    if not token_record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    result = await db.execute(
        select(models.AuthUser).where(
            models.AuthUser.id == token_record.auth_user_id
        )
    )

    auth_user = result.scalar_one_or_none()

    if not auth_user or not auth_user.is_active or not auth_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable"
        )

    return auth_user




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
        interests=payload.interests,
        latitude=payload.latitude,        # latitude
        longitude=payload.longitude       # longitude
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
        purpose="email_verification",
        otp_hash=hash_value(otp),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5)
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
        select(models.AuthUser).filter(models.AuthUser.email == payload.email).with_for_update()
    )
    auth_user = result.scalar_one_or_none()
    if not auth_user:
        raise HTTPException(status_code=OTP_USER_NOT_FOUND, detail=MSG_OTP_USER_NOT_FOUND)

    otp_result = await db.execute(
        select(models.EmailOTP)
        .filter(
            models.EmailOTP.auth_user_id == auth_user.id,
            models.EmailOTP.purpose == "email_verification",
            models.EmailOTP.is_used.is_(False)
        )
        .order_by(models.EmailOTP.created_at.desc())
        .limit(1)
        .with_for_update()
                  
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
async def login_user(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(models.AuthUser).where(
            models.AuthUser.email == payload.email
        )
    )

    auth_user = result.scalar_one_or_none()

    # Check email and password
    if not auth_user or not verify_value(
        payload.password,
        auth_user.password_hash
    ):
        raise HTTPException(
            status_code=LOGIN_UNAUTHORIZED,
            detail=MSG_INVALID_CREDENTIALS
        )


    # email verification
    if not auth_user.is_verified:
        raise HTTPException(
            status_code=LOGIN_FORBIDDEN,
            detail=MSG_EMAIL_NOT_VERIFIED
        )

    # Generate access and refresh tokens
    tokens = await create_token_pair(
        auth_user.id,
        db
    )

    await db.commit()

    return {
        "message": MSG_LOGIN_SUCCESS,
        "user_id": str(auth_user.user_id),
        "email": auth_user.email,
        **tokens
    }


@router.post("/refresh")
async def refresh_access_token(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
    db: AsyncSession = Depends(get_db)
):
    refresh_token = credentials.credentials

    # Validate refresh token
    token_record = await get_valid_token(
        refresh_token,
        "refresh",
        db
    )

    if not token_record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=MSG_TOKEN_REFRESHTOKEN_EXPIRED 
        )

    # Find the user
    result = await db.execute(
        select(models.AuthUser).where(
            models.AuthUser.id == token_record.auth_user_id
        )
    )

    auth_user = result.scalar_one_or_none()

    if not auth_user or not auth_user.is_active or not auth_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=USER_ACCOUNT_MISSING
        )

    # Revoke old refresh token (rotation)
    token_record.is_revoked = True

    # Generate a new access token and refresh token
    new_tokens = await create_token_pair(
        auth_user.id,
        db
    )

    await db.commit()

    return {
        "message": MSG_REFRESHTOKEN_SUCCESS,
        **new_tokens
    }


#forgot password 
@router.post(
    "/forgot-password",
    status_code=FORGOT_PASSWORD_SUCCESS
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db)
):

    # Step 1: Find the user using email
    result = await db.execute(
        select(models.AuthUser)
        .where(
            models.AuthUser.email == payload.email
        )
        .with_for_update()
    )

    auth_user = result.scalar_one_or_none()

    # Step 2: Check user availability
    if (
        not auth_user
        or not auth_user.is_active
        or not auth_user.is_verified
    ):
        return {
            "message": MSG_FORGOT_PASSWORD_SUCCESS
        }

    now = datetime.now(timezone.utc)

    # Step 3: Find previous OTP
    otp_result = await db.execute(
        select(models.EmailOTP)
        .where(
            models.EmailOTP.auth_user_id == auth_user.id,
            models.EmailOTP.purpose == "password_reset"
        )
        .order_by(models.EmailOTP.created_at.desc())
        .limit(1)
    )

    latest_otp = otp_result.scalar_one_or_none()

    # Step 4: Apply 60-second cooldown
    if latest_otp:
        if latest_otp.created_at + timedelta(seconds=60) > now:
            return {
                "message": MSG_FORGOT_PASSWORD_SUCCESS
            }

    # Step 5: Invalidate previous OTP
    await db.execute(
        update(models.EmailOTP)
        .where(
            models.EmailOTP.auth_user_id == auth_user.id,
            models.EmailOTP.purpose == "password_reset",
            models.EmailOTP.is_used.is_(False)
        )
        .values(is_used=True)
    )

    # Step 6: Generate new OTP
    otp = generate_otp()

    # Step 7: Store OTP in database
    otp_record = models.EmailOTP(
        auth_user_id=auth_user.id,
        purpose="password_reset",
        otp_hash=hash_value(otp),
        expires_at=now + timedelta(minutes=5),
        is_used=False,
        attempt_count=0
    )

    db.add(otp_record)
    await db.commit()

    # Step 8: Send OTP to email
    email_sent = await run_in_threadpool(
        send_otp_email,
        payload.email,
        otp
    )

    # Invalidate OTP if email sending fails
    if not email_sent:
        await db.execute(
            update(models.EmailOTP)
            .where(
                models.EmailOTP.id == otp_record.id
            )
            .values(is_used=True)
        )

        await db.commit()

    # Step 9: Return response
    return {
        "message": MSG_FORGOT_PASSWORD_SUCCESS
    }



#reset password
@router.post(
    "/reset-password",
    status_code=RESET_PASSWORD_SUCCESS
)
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db)
):

    # Step 1: Find user
    result = await db.execute(
        select(models.AuthUser)
        .where(
            models.AuthUser.email == payload.email
        )
        .with_for_update()
    )

    auth_user = result.scalar_one_or_none()

    # Step 2: Validate user
    if (
        not auth_user
        or not auth_user.is_active
        or not auth_user.is_verified
    ):
        raise HTTPException(
            status_code=RESET_PASSWORD_BAD_REQUEST,
            detail=MSG_RESET_OTP_INVALID
        )

    # Step 3: Find password reset OTP
    otp_result = await db.execute(
        select(models.EmailOTP)
        .where(
            models.EmailOTP.auth_user_id == auth_user.id,
            models.EmailOTP.purpose == "password_reset",
            models.EmailOTP.is_used.is_(False)
        )
        .order_by(models.EmailOTP.created_at.desc())
        .limit(1)
        .with_for_update()
    )

    otp_record = otp_result.scalar_one_or_none()

    # Step 4: Check OTP availability
    if not otp_record:
        raise HTTPException(
            status_code=RESET_PASSWORD_BAD_REQUEST,
            detail=MSG_RESET_OTP_INVALID
        )

    # Step 5: Check OTP expiry
    if otp_record.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=RESET_PASSWORD_BAD_REQUEST,
            detail=MSG_RESET_OTP_INVALID
        )

    # Step 6: Check maximum attempts
    if otp_record.attempt_count >= 5:
        raise HTTPException(
            status_code=RESET_PASSWORD_BAD_REQUEST,
            detail=MSG_RESET_OTP_MAX_ATTEMPTS
        )

    # Step 7: Verify OTP
    if not verify_value(
        payload.otp,
        otp_record.otp_hash
    ):

        otp_record.attempt_count += 1

        await db.commit()

        raise HTTPException(
            status_code=RESET_PASSWORD_BAD_REQUEST,
            detail=MSG_RESET_OTP_INVALID
        )

    # Step 8: Update new password
    auth_user.password_hash = hash_value(
        payload.new_password
    )

    # Step 9: Invalidate password reset OTPs
    await db.execute(
        update(models.EmailOTP)
        .where(
            models.EmailOTP.auth_user_id == auth_user.id,
            models.EmailOTP.purpose == "password_reset",
            models.EmailOTP.is_used.is_(False)
        )
        .values(is_used=True)
    )

    # Step 10: Revoke old tokens
    await db.execute(
        update(models.Token)
        .where(
            models.Token.auth_user_id == auth_user.id,
            models.Token.is_revoked.is_(False)
        )
        .values(is_revoked=True)
    )

    # Step 11: Save changes
    await db.commit()

    return {
        "message": MSG_RESET_PASSWORD_SUCCESS
    }

@router.post("/logout")
async def logout_user(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
    db: AsyncSession = Depends(get_db)
):
    refresh_token = credentials.credentials

    token_record = await get_valid_token(
        refresh_token,
        "refresh",
        db
    )

    if not token_record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=MSG_TOKEN_REFRESHTOKEN_EXPIRED
        )

    token_record.is_revoked = True

    await db.commit()

    return {
        "message": MSG_LOGOUT_SUCCESS
    }



#get Profile 
@router.get(
    "/profile",
    response_model=ProfileResponse
)
async def get_user_profile(
    current_user: models.AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Step 1: Find profile using user_id
    result = await db.execute(
        select(models.User).where(
            models.User.id == current_user.user_id
        )
    )

    user = result.scalar_one_or_none()

    # Check profile exists
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found"
        )

    # Return profile
    return {
        "user_id": str(user.id),
        "name": user.name,
        "email": current_user.email,
        "location": user.location,
        "interests": user.interests,
        "latitude": user.latitude,        # NEW
        "longitude": user.longitude       # NEW
    }



@router.patch(
    "/profile",
    response_model=ProfileResponse
)
async def update_user_profile(
    payload: ProfileUpdateRequest,
    current_user: models.AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    # Find the logged-in user's profile
    result = await db.execute(
        select(models.User).where(
            models.User.id == current_user.user_id
        )
    )

    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found"
        )

    # Step 2: Get only fields sent by the user
    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide at least one field to update"
        )

    # Step 3: Validate non-nullable fields
    if "name" in update_data and update_data["name"] is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Name cannot be null"
        )

    if "interests" in update_data and update_data["interests"] is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Interests cannot be null"
        )

    #  Update only provided fields
    for field, value in update_data.items():
        setattr(user, field, value)

    # Save changes
    await db.commit()

    # Refresh updated database object
    await db.refresh(user)

    #  Return updated profile
    return {
        "user_id": str(user.id),
        "name": user.name,
        "email": current_user.email,
        "location": user.location,
        "interests": user.interests,
        "latitude": user.latitude,        # NEW
        "longitude": user.longitude       # NEW
    }
