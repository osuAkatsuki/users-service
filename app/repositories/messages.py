import app.state


async def delete_many_by_sender_id(sender_id: int, /) -> None:
    query = """\
        DELETE FROM messages
        WHERE sender_id = :sender_id
    """
    params = {"sender_id": sender_id}
    await app.state.database.execute(query, params)
