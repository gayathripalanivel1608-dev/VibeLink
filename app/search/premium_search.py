from uuid import UUID

from sqlalchemy import Numeric, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models
from .location_search import eligible_users_query
from .name_search import normalize_interests
from .search_schemas import (
    PremiumSearchResponse,
    PremiumUserItem,
    has_next_page,
)


async def search_premium_users(
    db: AsyncSession,
    current_user_id: UUID,
    location: str | None,
    latitude: float | None,
    longitude: float | None,
    interests: list[str],
    page: int,
    page_size: int,
) -> PremiumSearchResponse:
    query = eligible_users_query(current_user_id)

    if location and location.strip():
        query = query.where(
            func.lower(func.trim(models.User.location)).contains(
                location.strip().lower(), autoescape=True
            )
        )
    elif latitude is not None and longitude is not None:
        query = query.where(
            func.round(cast(models.User.latitude, Numeric), 2)
            == func.round(cast(latitude, Numeric), 2),
            func.round(cast(models.User.longitude, Numeric), 2)
            == func.round(cast(longitude, Numeric), 2),
        )

    selected_interests = sorted(normalize_interests(interests))
    if selected_interests:
        interest_values = (
            func.jsonb_array_elements_text(models.User.interests)
            .table_valued("value")
            .alias("interest_values")
        )
        query = query.where(
            select(1)
            .select_from(interest_values)
            .where(
                func.lower(func.trim(interest_values.c.value)).in_(
                    selected_interests
                )
            )
            .correlate(models.User)
            .exists()
        )

    count_query = query.order_by(None).with_only_columns(
        models.User.id
    ).subquery()
    total = (
        await db.execute(select(func.count()).select_from(count_query))
    ).scalar_one()

    result = await db.execute(
        query.order_by(func.lower(models.User.name), models.User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    users = result.scalars().all()

    current_result = await db.execute(
        select(models.User.interests).where(models.User.id == current_user_id)
    )
    current_interests = normalize_interests(current_result.scalar_one_or_none())

    compare_with = set(selected_interests) or current_interests

    items = []
    for user in users:
        user_interests = user.interests or []
        items.append(
            PremiumUserItem(
                id=user.id,
                name=user.name,
                location=user.location,
                interests=user_interests,
                shared_interests=sorted(
                    compare_with & normalize_interests(user_interests)
                ),
            )
        )

    return PremiumSearchResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        has_next=has_next_page(page, page_size, total),
    )
