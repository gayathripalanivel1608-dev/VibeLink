from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models
from ..authenticate.auth import get_current_user     
from ..database import get_db
from .search_constants import (
    ALLOWED_INTERESTS,
    PREMIUM,
    MSG_PREMIUM_ONLY,
    MSG_PROFILE_NOT_FOUND,
)
from .search_schemas import InterestOptionsResponse


router = APIRouter(tags=["Search"])


# =====================================================
# SHARED DEPENDENCIES (everyone uses these)
# =====================================================

async def get_current_profile(
    auth_user: models.AuthUser = Depends(get_current_user),   # 401 if token is bad
    db: AsyncSession = Depends(get_db),
) -> models.User:
    """
    Returns the logged-in user's row from the users table.
    Subscription is read from the DB on EVERY request, so changing it
    in pgAdmin works immediately with the same token.
    The user id is  user.id  (use it to exclude yourself from results).
    """
    result = await db.execute(
        select(models.User).where(models.User.id == auth_user.user_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=MSG_PROFILE_NOT_FOUND,
        )
    return user


async def require_premium(
    user: models.User = Depends(get_current_profile),
) -> models.User:
    """Put this on premium endpoints. General users get 403."""
    if user.subscription != PREMIUM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=MSG_PREMIUM_ONLY,
        )
    return user


# =====================================================
# public endpoint (no token needed)
# =====================================================

@router.get("/search/options", response_model=InterestOptionsResponse)
async def get_interest_options():
    return {"interests": ALLOWED_INTERESTS}


