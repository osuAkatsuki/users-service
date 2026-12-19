import httpx

from app import settings

assets_service_http_client = httpx.AsyncClient(
    base_url=settings.ASSETS_SERVICE_BASE_URL,
    headers={"X-Api-Key": settings.ASSETS_SERVICE_API_KEY},
    # account deletion makes two calls, and the admin panel waits 30 seconds for it
    timeout=10,
)


async def delete_avatar_by_user_id(user_id: int) -> None:
    response = await assets_service_http_client.delete(
        f"/api/v1/users/{user_id}/avatar",
    )
    response.raise_for_status()


async def delete_profile_background_by_user_id(user_id: int) -> None:
    response = await assets_service_http_client.delete(
        f"/api/v1/users/{user_id}/profile-background",
    )
    response.raise_for_status()
