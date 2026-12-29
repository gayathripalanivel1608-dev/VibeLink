from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models
from ..authenticate.auth import get_current_user
from ..database import get_db
from .interest_filters import search_by_interests
from .location_search import search_by_location
from .name_search import search_users_by_name
from .premium_search import search_premium_users
from .recommendations import get_recommendations
from .search_constants import (
    ALLOWED_INTERESTS,
    PREMIUM,
    RECOMMENDATION_DEFAULT_LIMIT,
    RECOMMENDATION_MAX_LIMIT,
    RECOMMENDATION_MIN_LIMIT,
    MSG_PREMIUM_ONLY,
    MSG_PROFILE_NOT_FOUND,
    MSG_COMBINED_NOT_ALLOWED,
)
from .search_schemas import (
    InterestOptionsResponse,
    PremiumSearchResponse,
    RecommendationResponse,
    SearchResponse,
    check_location_or_coordinates,
    clean_interest_filter,
    clean_name,
    resolve_page_size,
    error_422
)

router = APIRouter(tags=["Search"])


async def get_current_profile(
    auth_user: models.AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> models.User:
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
    if user.subscription != PREMIUM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=MSG_PREMIUM_ONLY,
        )
    return user


@router.get("/search/options", response_model=InterestOptionsResponse)
async def get_interest_options():
    return {"interests": ALLOWED_INTERESTS}


@router.get("/search/users/location", response_model=SearchResponse)
async def location_search(
    request: Request,
    location: str | None = Query(default=None),
    latitude: float | None = Query(default=None),
    longitude: float | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=None),
    user: models.User = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    if "interests" in request.query_params:
        raise error_422(MSG_COMBINED_NOT_ALLOWED)
    
    location, latitude, longitude = check_location_or_coordinates(
        location, latitude, longitude, required=True
    )
    page_size = resolve_page_size(page_size, user.subscription)
    return await search_by_location(
        db=db,
        current_user_id=user.id,
        location=location,
        latitude=latitude,
        longitude=longitude,
        page=page,
        page_size=page_size,
    )


@router.get("/search/users/interests", response_model=SearchResponse)
async def interest_search(
    request: Request,
    interests: list[str] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=None),
    user: models.User = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    if any(key in request.query_params for key in ("location", "latitude", "longitude")):
        raise error_422(MSG_COMBINED_NOT_ALLOWED)
    
    interests = clean_interest_filter(
        interests, user.subscription, required=True
    )
    page_size = resolve_page_size(page_size, user.subscription)
    return await search_by_interests(
        db=db,
        current_user_id=user.id,
        interests=interests,
        page=page,
        page_size=page_size,
    )


@router.get("/search/users/premium", response_model=PremiumSearchResponse)
async def premium_search(
    location: str | None = Query(default=None),
    latitude: float | None = Query(default=None),
    longitude: float | None = Query(default=None),
    interests: list[str] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=None),
    user: models.User = Depends(require_premium),
    db: AsyncSession = Depends(get_db),
):
    location, latitude, longitude = check_location_or_coordinates(
        location, latitude, longitude, required=False
    )
    interests = clean_interest_filter(
        interests, user.subscription, required=False
    )
    # Preserve existing backend behavior: at least one filter required.
    # Flutter combined search requires both location (or GPS) and interests.
    if location is None and latitude is None and not interests:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Location or interests are required",
        )
    page_size = resolve_page_size(page_size, user.subscription)
    return await search_premium_users(
        db=db,
        current_user_id=user.id,
        location=location,
        latitude=latitude,
        longitude=longitude,
        interests=interests or [],
        page=page,
        page_size=page_size,
    )


# Single premium-only name endpoint; the duplicate /namepremium route is removed.
@router.get("/search/users/name", response_model=PremiumSearchResponse)
async def name_search(
    name: str = Query(...),
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=None),
    user: models.User = Depends(require_premium),
    db: AsyncSession = Depends(get_db),
):
    name = clean_name(name)
    page_size = resolve_page_size(page_size, user.subscription)
    return await search_users_by_name(
        db=db,
        current_user_id=user.id,
        name=name,
        page=page,
        page_size=page_size,
        premium=True,
    )
@router.get("/search/recommendations", response_model=RecommendationResponse)
async def recommend_users(
    limit: int = Query(
        default=RECOMMENDATION_DEFAULT_LIMIT,
        ge=RECOMMENDATION_MIN_LIMIT,
        le=RECOMMENDATION_MAX_LIMIT,
    ),
    user: models.User = Depends(require_premium),
    db: AsyncSession = Depends(get_db),
):
    return await get_recommendations(
        db=db,
        current_user=user,
        limit=limit,
    )
