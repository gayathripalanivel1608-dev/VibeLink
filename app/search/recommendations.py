from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models
from .search_constants import (
    LOCATION_MATCH_POINTS,
    MSG_NO_RECOMMENDATIONS,
    REASON_BOTH,
    REASON_INTERESTS,
    REASON_LOCATION,
    SHARED_INTEREST_POINTS,
)
from .search_schemas import RecommendationItem, RecommendationResponse


def _normalize_interests(interests: list[str] | None) -> list[str]:
    if not interests:
        return []
    seen = set()
    cleaned = []
    for item in interests:
        val = str(item).strip().lower()
        if val and val not in seen:
            seen.add(val)
            cleaned.append(val)
    return cleaned


def _check_location_match(current_user: models.User, candidate: models.User) -> bool:
    # 1. Case-insensitive trimmed text match
    user_loc = (current_user.location or "").strip().lower()
    cand_loc = (candidate.location or "").strip().lower()
    if user_loc and cand_loc and user_loc == cand_loc:
        return True

    # 2. Rounded coordinates match (2 decimal places)
    if (
        current_user.latitude is not None
        and current_user.longitude is not None
        and candidate.latitude is not None
        and candidate.longitude is not None
    ):
        if (
            round(float(current_user.latitude), 2) == round(float(candidate.latitude), 2)
            and round(float(current_user.longitude), 2) == round(float(candidate.longitude), 2)
        ):
            return True

    return False


async def get_recommendations(
    db: AsyncSession,
    current_user: models.User,
    limit: int,
) -> RecommendationResponse:
    # Fetch all verified, active users excluding the current user
    stmt = (
        select(models.User)
        .join(models.AuthUser, models.AuthUser.user_id == models.User.id)
        .where(
            models.AuthUser.is_verified.is_(True),
            models.AuthUser.is_active.is_(True),
            models.User.id != current_user.id,
        )
    )
    result = await db.execute(stmt)
    candidates = result.scalars().all()

    current_interests = _normalize_interests(current_user.interests)
    current_interest_set = set(current_interests)

    scored_candidates: list[tuple[int, str, RecommendationItem]] = []

    for candidate in candidates:
        candidate_interests = _normalize_interests(candidate.interests)
        shared = [
            interest for interest in candidate_interests
            if interest in current_interest_set
        ]
        shared_interest_count = len(shared)
        location_matched = _check_location_match(current_user, candidate)
        location_match = 1 if location_matched else 0

        score = (SHARED_INTEREST_POINTS * shared_interest_count) + (
            LOCATION_MATCH_POINTS * location_match
        )

        # Exclude users with score 0
        if score <= 0:
            continue

        if shared_interest_count > 0 and location_matched:
            reason = REASON_BOTH
        elif shared_interest_count > 0:
            reason = REASON_INTERESTS
        else:
            reason = REASON_LOCATION

        item = RecommendationItem(
            id=candidate.id,
            name=candidate.name,
            location=candidate.location,
            interests=candidate_interests,
            shared_interests=shared,
            reason=reason,
        )
        scored_candidates.append((score, (candidate.name or "").lower(), item))

    # Order by score descending, then name A-Z
    scored_candidates.sort(key=lambda entry: (-entry[0], entry[1]))

    top_items = [entry[2] for entry in scored_candidates[:limit]]
    message = (
        f"{len(top_items)} recommendations found"
        if top_items
        else MSG_NO_RECOMMENDATIONS
    )

    return RecommendationResponse(items=top_items, message=message)
