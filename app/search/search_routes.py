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

from fastapi import Query

from .location_search import search_by_location
from .interest_filters import search_by_interests

from .search_schemas import (
    SearchResponse,
    check_location_or_coordinates,
    clean_interest_filter,
    resolve_page_size,
)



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



# =====================================================
# LOCATION SEARCH API
# =====================================================

@router.get(
    "/search/users/location",
    response_model=SearchResponse,
)
async def location_search(
    location: str | None = Query(default=None),
    latitude: float | None = Query(default=None),
    longitude: float | None = Query(default=None),#search?location = "chennai",#search/lat =52,long=20 
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=None),
    user: models.User = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):

    location, latitude, longitude = (
        check_location_or_coordinates(
            location,
            latitude,
            longitude,
            required=True,
        )
    )

    page_size = resolve_page_size(
        page_size,
        user.subscription,
    )

    return await search_by_location(
        db=db,
        current_user_id=user.id,
        location=location,
        latitude=latitude,
        longitude=longitude,
        page=page,
        page_size=page_size,
    )

# =====================================================
# INTEREST SEARCH API
# =====================================================

@router.get(
    "/search/users/interests",
    response_model=SearchResponse,
)
async def interest_search(
    interests: list[str] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=None),
    user: models.User = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):

    interests = clean_interest_filter(
        interests,
        user.subscription,
        required=True,
    )

    page_size = resolve_page_size(
        page_size,
        user.subscription,
    )

    return await search_by_interests(
        db=db,
        current_user_id=user.id,
        interests=interests,
        page=page,
        page_size=page_size,
    )



