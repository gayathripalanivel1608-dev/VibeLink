from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession
from .. import models
from .location_search import (
    paginate_users,
    eligible_users_query
)
from .search_schemas import SearchResponse

#search by interest
async def search_by_interests(
    db:AsyncSession,
    current_user_id :UUID,
    interests :list[str],
    page:int,
    page_size:int,
)-> SearchResponse:

    query = eligible_users_query(current_user_id)

    conditions =[
        models.User.interests.contains([interest])
        for interest in interests
    ]
    query =query.where(or_(*conditions))

    return await paginate_users(
        db,query,page,page_size
    )