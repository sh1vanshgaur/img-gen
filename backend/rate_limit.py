from sqlalchemy import case, delete, or_
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import sessionmaker

from .storage import RateLimitRow


def admit(sessions: sessionmaker, client: str, timestamp: int, limit: int) -> int:
    """Return zero for an admitted attempt or the seconds to the next UTC hour."""
    hour, seconds = divmod(timestamp, 3600)
    add = insert(RateLimitRow).values(client=client, hour=hour, attempts=1)
    next_attempt = add.on_conflict_do_update(
        index_elements=[RateLimitRow.client],
        set_={
            "hour": hour,
            "attempts": case((RateLimitRow.hour == hour, RateLimitRow.attempts + 1), else_=1),
        },
        where=or_(RateLimitRow.hour != hour, RateLimitRow.attempts < limit),
    )
    with sessions.begin() as session:
        session.execute(delete(RateLimitRow).where(RateLimitRow.hour < hour - 24))
        return 0 if session.execute(next_attempt).rowcount == 1 else 3600 - seconds
