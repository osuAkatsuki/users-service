import app.state


async def delete_one_by_user_id(user_id: int, /) -> None:
    query = """\
        DELETE FROM profile_backgrounds
        WHERE uid = :user_id
    """
    params = {"user_id": user_id}
    await app.state.database.execute(query, params)
