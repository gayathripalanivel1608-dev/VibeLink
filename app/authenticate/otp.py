import os
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select,update
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext

from .. import models
from ..authenticate.email_service import generate_otp, send_otp_email
from .status_codes import (
    OTP_USER_NOT_FOUND,
    OTP_BAD_REQUEST,
    OTP_RESEND_TOO_MANY_REQUESTS,
    OTP_EMAIL_SEND_FAILED,

    MSG_OTP_USER_NOT_FOUND,
    MSG_OTP_ALREADY_VERIFIED,
    MSG_OTP_NOT_FOUND,
    MSG_OTP_MAX_ATTEMPTS,
    MSG_OTP_RESEND_COOLDOWN,
    MSG_OTP_RESEND_SUCCESS,
    MSG_OTP_EMAIL_SEND_FAILED



)

# OTP rules
OTP_EXPIRY_MINUTES = 25
MAX_OTP_ATTEMPTS = 5

# Resend cooldown from .env
OTP_RESEND_COOLDOWN_SECONDS = int(
    os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60")
)

#Uses Argon2 to hash OTPs before storing them in the database
pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto",
    argon2__type="ID"
)


async def resend_otp(email: str, db: AsyncSession):

    #Find the authentication user using the provided email
    result = await db.execute(
        select(models.AuthUser).where(
            models.AuthUser.email == email
        ) .with_for_update()
    )

    #Retrieve the matching user, or None if the email is not registered
    auth_user = result.scalar_one_or_none()

    if not auth_user:
        raise HTTPException(
            status_code=OTP_USER_NOT_FOUND,
            detail=MSG_OTP_USER_NOT_FOUND
        )

    #Check whether email is already verified
    if auth_user.is_verified:
        raise HTTPException(
            status_code=OTP_BAD_REQUEST,
            detail=MSG_OTP_ALREADY_VERIFIED
        )

    #Retrieve the latest OTP record associated with this user
    #Sort by creation time in descending order to get the newest OTP
    result = await db.execute(
        select(models.EmailOTP)
        .where(
            models.EmailOTP.auth_user_id == auth_user.id,
            models.EmailOTP.purpose == "email_verification"

        )
        .order_by(models.EmailOTP.created_at.desc())
        .limit(1)
    )

    otp_record = result.scalar_one_or_none()

    if not otp_record:
        raise HTTPException(
            status_code=OTP_BAD_REQUEST,
            detail=MSG_OTP_NOT_FOUND
        )

    #Check whether the maximum number of incorrect attempts is reached
    if otp_record.attempt_count >= MAX_OTP_ATTEMPTS:
        raise HTTPException(
            status_code=OTP_BAD_REQUEST,
            detail=MSG_OTP_MAX_ATTEMPTS
        )

    #Check whether the resend cooldown period has passed
    now = datetime.now(timezone.utc)

    if otp_record.created_at is not None:
        elapsed_seconds = (
            now - otp_record.created_at
        ).total_seconds()

        remaining_seconds = (
            OTP_RESEND_COOLDOWN_SECONDS - elapsed_seconds
        )

        if remaining_seconds > 0:
            raise HTTPException(
                status_code=OTP_RESEND_TOO_MANY_REQUESTS,
                detail=(
                    f"{MSG_OTP_RESEND_COOLDOWN} "
                    f"{int(remaining_seconds) + 1} seconds "
                    "before requesting another OTP"
                )
            )

    #Generate a new OTP
    otp = generate_otp()

    #Invalidate the previous OTP
    otp_record.is_used = True

    #Create a new OTP record
    new_otp_record = models.EmailOTP(
        auth_user_id=auth_user.id,
        otp_hash=pwd_context.hash(otp),
        purpose="email_verification",
        expires_at=now + timedelta(
            minutes=OTP_EXPIRY_MINUTES
        ),
        attempt_count=0
    )

    db.add(new_otp_record)
    await db.commit()

    #Send the new OTP through existing email service
    email_sent = send_otp_email(auth_user.email, otp)

    if not email_sent:
        raise HTTPException(
            status_code=OTP_EMAIL_SEND_FAILED,
            detail=MSG_OTP_EMAIL_SEND_FAILED
        )

    return {
        "message": MSG_OTP_RESEND_SUCCESS,
        "expires_in_minutes": OTP_EXPIRY_MINUTES,
        "resend_cooldown_seconds": OTP_RESEND_COOLDOWN_SECONDS
    }
