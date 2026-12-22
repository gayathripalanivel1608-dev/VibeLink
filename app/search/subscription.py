
from fastapi import APIRouter, Depends

from .. import models

from .search_routes import get_current_profile
from .search_schemas import SubscriptionResponse


router = APIRouter(tags=["Subscription"])


@router.get(
    "/subscription/me",
    response_model=SubscriptionResponse,
)
async def get_my_subscription(
    user: models.User = Depends(get_current_profile),
):

    return SubscriptionResponse(
        subscription=user.subscription
    )
