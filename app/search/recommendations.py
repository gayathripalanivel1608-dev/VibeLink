from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models
from .search_constants import PREMIUM
from .search_schemas import RecommendationItem, RecommendationResponse


def _build_reason(shared_count: int, location_match: int) -> str:
    if shared_count > 0 and location_match == 1:
        interest_label = "interest" if shared_count == 1 else "interests"
        return f"Shares {shared_count} {interest_label} and matches your location"
    if shared_count > 0:
        interest_label = "interest" if shared_count == 1 else "interests"
        return f"Shares {shared_count} {interest_label} with you"
    return "Matches your location"


async def get_user_recommendations(
    db: AsyncSession,
    current_user: models.User,
) -> RecommendationResponse:
    """
    Generate personalized user recommendations for general and premium users.
    Formula: Score = (2 * shared_interest_count) + (3 * location_match)
    - Users with score == 0 are excluded.
    - Ordered by score DESC, then name ASC (A-Z).
    - Limits: General -> top 5, Premium -> top 20.
    """
    limit = 20 if current_user.subscription == PREMIUM else 5

    stmt = (
        select(models.User)
        .join(models.AuthUser, models.AuthUser.user_id == models.User.id)
        .where(
            and_(
                models.User.id != current_user.id,
                models.AuthUser.is_verified.is_(True),
                models.AuthUser.is_active.is_(True),
            )
        )
    )
    result = await db.execute(stmt)
    candidates = result.scalars().all()

    current_interest_set = {i.lower() for i in (current_user.interests or [])}
    current_location = (current_user.location or "").strip().lower()
    curr_lat = round(current_user.latitude, 2) if current_user.latitude is not None else None
    curr_lon = round(current_user.longitude, 2) if current_user.longitude is not None else None

    scored_candidates: list[tuple[int, str, RecommendationItem]] = []

    for candidate in candidates:
        candidate_interests = [i.lower() for i in (candidate.interests or [])]
        shared_interests = [
            i for i in candidate_interests if i in current_interest_set
        ]
        shared_interest_count = len(shared_interests)

        candidate_location = (candidate.location or "").strip().lower()
        cand_lat = round(candidate.latitude, 2) if candidate.latitude is not None else None
        cand_lon = round(candidate.longitude, 2) if candidate.longitude is not None else None

        has_coord_match = (
            curr_lat is not None
            and curr_lon is not None
            and cand_lat == curr_lat
            and cand_lon == curr_lon
        )
        has_text_match = bool(
            current_location
            and candidate_location
            and (
                current_location in candidate_location
                or candidate_location in current_location
            )
        )
        location_match = 1 if (has_coord_match or has_text_match) else 0

        score = (2 * shared_interest_count) + (3 * location_match)

        # Users with a score of 0 are excluded
        if score == 0:
            continue

        user_name = candidate.name

        item = RecommendationItem(
            id=candidate.id,
            name=user_name,
            location=candidate.location,
            interests=candidate.interests or [],
            shared_interests=shared_interests,
            reason=_build_reason(shared_interest_count, location_match),
        )
        scored_candidates.append((score, user_name.lower(), item))

    # Ordered by score descending, followed by name alphabetical (A-Z)
    scored_candidates.sort(key=lambda row: (-row[0], row[1]))
    top_items = [row[2] for row in scored_candidates[:limit]]

    if not top_items:
        message = "No matching recommendations found yet. Add interests or location to get recommendations."
    else:
        message = f"Found {len(top_items)} recommended users."

    return RecommendationResponse(items=top_items, message=message)
