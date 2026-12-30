from uuid import UUID

from sqlalchemy import Numeric,cast,func, select #use the database query like func(lowercase) ,select
from sqlalchemy.ext.asyncio import AsyncSession
from .. import models
from .search_schemas import ( #import from other file
    UserItem,
    SearchResponse,
    has_next_page,
)

#Get Eligible_users
def eligible_users_query(current_user_id :UUID):

    verified_active_user = (
        select(models.AuthUser.user_id)
        .where(
           models.AuthUser.user_id == models.User.id,
           models.AuthUser.is_verified.is_(True),
           models.AuthUser.is_active.is_(True) 
           ).exists()
    )
    return select(models.User).where(
        models.User.id != current_user_id,
        verified_active_user
    )

#pagination=(check page by page)
async def paginate_users(
        db:AsyncSession,
        query,
        page:int ,
        page_size:int,
)-> SearchResponse:

    count_query = select(func.count()).select_from(
        query.order_by(None).subquery())
    
    #like total =25
    total = (await db.execute(count_query)).scalar_one()

    query = (
        query.order_by(
            func.lower(models.User.name),
            models.User.id,
        )
        .offset((page -1 )* page_size)
        .limit(page_size)
         )

    result = await db.execute(query)
    users = result.scalars().all()

    items = [ 
        UserItem(
        id = user.id,
        name = user.name,
        location = user.location,
        interests=user.interests or [],
     )
        for user in users
    ]

    return SearchResponse(
        items=items,
        page = page,
        page_size=page_size,
        total = total,
        has_next= has_next_page(page,page_size,total),
    )

#search by coordinates or location
async def search_by_location(
    db: AsyncSession,
    current_user_id: UUID,
    location: str | None,
    latitude: float | None,
    longitude: float | None,
    page: int,
    page_size: int,
) -> SearchResponse:

    query =eligible_users_query(current_user_id)

    if location is not None:
        query = query.where(
            func.lower(models.User.location).contains(
                location.lower(),
                autoescape = True
            )
        )

    elif latitude is not None and longitude is not None:

        query = query.where(
            models.User.latitude.is_not(None),
            models.User.longitude.is_not(None),

            func.round(
                cast(models.User.latitude, Numeric), 2
                ) == func.round(
                cast(latitude, Numeric), 2
                ),

            func.round(
                cast(models.User.longitude, Numeric), 2
                ) == func.round(
                cast(longitude, Numeric), 2
                 ),
        )

    return await paginate_users(
        db, query, page, page_size
    )
    