import secrets
import hashlib
from datetime import datetime,timedelta,timezone
from sqlalchemy  import select
from sqlalchemy.ext.asyncio import AsyncSession
from .. import models


#expiry timing 
ACCESS_TOKEN_EXPIRE_MINUTES = 60
REFRESH_TOKEN_EXPIRE_DAYS = 7


#TOKEN HASH TYPE
def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

#genarate token types
def generate_token() -> str:
    return secrets.token_urlsafe(32)


#create access and refresh token

async def create_token_pair(
    auth_user_id,
    db: AsyncSession
):
    now = datetime.now(timezone.utc)

    access_token = generate_token()
    refresh_token = generate_token()
 

    access_expires = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    refresh_expires = now + timedelta(
        days=REFRESH_TOKEN_EXPIRE_DAYS
    )

    # Store only hashed tokens in the database
    access_record = models.Token(
        auth_user_id=auth_user_id,
        token_hash=hash_token(access_token),
        token_type="access",
        expires_at=access_expires
    )

    refresh_record = models.Token(
        auth_user_id=auth_user_id,
        token_hash=hash_token(refresh_token),
        token_type="refresh",
        expires_at=refresh_expires
    )

    db.add_all([access_record, refresh_record])

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer", 
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60, #15*60 = 900s
        "refresh_expires_in": REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60  # 7*24*60*60 =?s
    }




#valid token
async def get_valid_token(
    token: str,
    token_type: str,
    db: AsyncSession
):
    result = await db.execute(
        select(models.Token).where(
            models.Token.token_hash == hash_token(token),
            models.Token.token_type == token_type,
            models.Token.is_revoked.is_(False)
        )
    )

    token_record = result.scalar_one_or_none()

    #doesn't in database
    if not token_record:
        return None

    # Check token expiry
    expires_at = token_record.expires_at

    #convert the doesn't know timezone information, assume it is UTC
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    #if it expires:
    if expires_at <= datetime.now(timezone.utc):
         return None

    return token_record
