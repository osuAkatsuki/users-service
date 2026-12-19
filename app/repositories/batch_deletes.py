import app.state

BATCH_SIZE = 1_000


async def delete_in_batches(table: str, *, column: str, value: int) -> None:
    """\
    Delete rows by their ids. Deleting directly by a column that isn't indexed, or
    that matches much of the table, makes MySQL lock every row until the commit.
    """
    while True:
        recs = await app.state.database.fetch_all(
            f"SELECT id FROM {table} WHERE {column} = :value LIMIT {BATCH_SIZE}",
            {"value": value},
        )
        if not recs:
            return None

        ids = ", ".join(str(int(rec["id"])) for rec in recs)
        await app.state.database.execute(f"DELETE FROM {table} WHERE id IN ({ids})")
