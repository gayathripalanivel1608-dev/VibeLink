from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models
from .location_search import eligible_users_query
from .search_schemas import (
    PremiumSearchResponse,
    PremiumUserItem,
    has_next_page,
)


def normalize_interests(values) -> set[str]:
    return {
        value.strip().lower()
        for value in (values or [])
        if isinstance(value, str) and value.strip()
    }


async def search_users_by_name(
    db: AsyncSession,
    current_user_id: UUID,
    name: str,
    page: int,
    page_size: int,
    premium: bool = True,
) -> PremiumSearchResponse:
    # The route enforces premium authorization. Retain premium parameter
    # to avoid breaking existing service callers using this signature.
    query = eligible_users_query(current_user_id)
    query = query.where(
        func.lower(models.User.name).contains(
            name.strip().lower(), autoescape=True
        )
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

    items = []
    for user in users:
        interests = user.interests or []
        items.append(
            PremiumUserItem(
                id=user.id,
                name=user.name,
                location=user.location,
                interests=interests,
                shared_interests=sorted(
                    current_interests & normalize_interests(interests)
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
