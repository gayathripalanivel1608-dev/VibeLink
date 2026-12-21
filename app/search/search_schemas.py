from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .search_constants import *      # limits, messages, ALLOWED_INTERESTS, GENERAL, PREMIUM


def error_422(message: str) -> HTTPException:
    """All validation errors in search return 422."""
    return HTTPException(status_code=422, detail=message)


# =====================================================
# validation helpers (call from endpoints)
# =====================================================

def clean_location(location: str | None) -> str | None:
    """Trim spaces, check 2-150 characters. Not sent (None) -> None."""
    if location is None:
        return None
    location = location.strip()
    if not (LOCATION_MIN_LENGTH <= len(location) <= LOCATION_MAX_LENGTH):
        raise error_422(MSG_LOCATION_LENGTH)      # blank or whitespace-only fails here too
    return location


def clean_coordinates(latitude: float | None, longitude: float | None):
    """Both or neither, range check, round to 2 decimals."""
    if (latitude is None) != (longitude is None):
        raise error_422(MSG_COORDINATES_TOGETHER)
    if latitude is None:
        return None, None
    if not -90 <= latitude <= 90:
        raise error_422(MSG_LATITUDE_RANGE)
    if not -180 <= longitude <= 180:
        raise error_422(MSG_LONGITUDE_RANGE)
    return round(latitude, 2), round(longitude, 2)   # 13.0827 -> 13.08


def check_location_or_coordinates(location, latitude, longitude, required=True):
    """
    Rule: location text OR latitude+longitude, never both.
    required=True  -> one of them must be sent (location search)
    required=False -> both may be missing (premium search with only interests)
    Returns (location, latitude, longitude), all cleaned.
    """
    has_coordinates = latitude is not None or longitude is not None
    if location is not None and has_coordinates:
        raise error_422(MSG_LOCATION_AND_COORDINATES)
    location = clean_location(location)
    latitude, longitude = clean_coordinates(latitude, longitude)
    if required and location is None and latitude is None:
        raise error_422(MSG_LOCATION_OR_COORDINATES_REQUIRED)
    return location, latitude, longitude


def clean_interest_filter(interests: list[str] | None, subscription: str, required=True):
    """
    Lowercase, no duplicates, must be in allowed list.
    Max 3 interests for general, 10 for premium.
    """
    if not interests:
        if required:
            raise error_422(MSG_INTERESTS_REQUIRED)
        return []

    cleaned = [item.strip().lower() for item in interests]

    if len(set(cleaned)) != len(cleaned):
        raise error_422(MSG_INTERESTS_DUPLICATE)

    for item in cleaned:
        if item not in ALLOWED_INTERESTS:
            raise error_422(f"{MSG_INTEREST_INVALID}: {item}")

    max_allowed = PREMIUM_MAX_INTERESTS if subscription == PREMIUM else GENERAL_MAX_INTERESTS
    if len(cleaned) > max_allowed:
        raise error_422(f"{MSG_INTERESTS_TOO_MANY} (max {max_allowed})")

    return cleaned


def clean_name(name: str) -> str:
    """Trim spaces, check 2-100 characters."""
    name = name.strip()
    if not (NAME_MIN_LENGTH <= len(name) <= NAME_MAX_LENGTH):
        raise error_422(MSG_NAME_LENGTH)
    return name


def resolve_page_size(page_size: int | None, subscription: str) -> int:
    """
    General: 1-10 (default 10). Premium: 1-50 (default 20).
    Uses the user's CURRENT subscription from the database.
    """
    if subscription == PREMIUM:
        default, maximum = PREMIUM_DEFAULT_PAGE_SIZE, PREMIUM_MAX_PAGE_SIZE
    else:
        default, maximum = GENERAL_DEFAULT_PAGE_SIZE, GENERAL_MAX_PAGE_SIZE

    if page_size is None:
        return default
    if not 1 <= page_size <= maximum:
        raise error_422(f"{MSG_PAGE_SIZE_INVALID} (1-{maximum})")
    return page_size


def has_next_page(page: int, page_size: int, total: int) -> bool:
    """True if more results exist after this page."""
    return page * page_size < total


# =====================================================
# response schemas
# They contain ONLY allowed fields, so latitude, longitude, email,
# is_verified, is_active and subscription can never leak.
# =====================================================

class UserItem(BaseModel):
    """One user in location / interests / name search."""
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    location: str | None = None
    interests: list[str] = Field(default_factory=list)


class PremiumUserItem(UserItem):
    """Premium search adds shared_interests."""
    shared_interests: list[str] = Field(default_factory=list)


class RecommendationItem(PremiumUserItem):
    """Recommendations add the reason."""
    reason: str


class SearchResponse(BaseModel):
    """Used by location, interests and name search."""
    items: list[UserItem]
    page: int
    page_size: int
    total: int
    has_next: bool


class PremiumSearchResponse(BaseModel):
    items: list[PremiumUserItem]
    page: int
    page_size: int
    total: int
    has_next: bool


class RecommendationResponse(BaseModel):
    items: list[RecommendationItem]
    message: str


class InterestOptionsResponse(BaseModel):
    interests: list[str]


class SubscriptionResponse(BaseModel):
    subscription: str