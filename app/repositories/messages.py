from app.repositories.batch_deletes import delete_in_batches


async def delete_many_by_sender_id(sender_id: int, /) -> None:
    await delete_in_batches("messages", column="sender_id", value=sender_id)
