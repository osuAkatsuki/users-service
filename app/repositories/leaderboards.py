import app.state

BOARD_MODES = {
    "leaderboard": ("std", "taiko", "ctb", "mania"),
    "relaxboard": ("std", "taiko", "ctb"),
    "autoboard": ("std",),
}


async def remove_user(user_id: int, /, *, country: str) -> None:
    async with app.state.redis.pipeline() as pipe:
        for board, modes in BOARD_MODES.items():
            for mode in modes:
                await pipe.zrem(f"ripple:{board}:{mode}", user_id)
                await pipe.zrem(f"ripple:{board}:{mode}:{country.lower()}", user_id)
        await pipe.execute()
