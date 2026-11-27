from datetime import date
from math import floor

from sqlalchemy import update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import sessionmaker

from .storage import DailyUsage


class Quota:
    def __init__(self, sessions: sessionmaker, limit: float):
        self.sessions = sessions
        self.limit = limit

    def remaining(self, day: date) -> float:
        with self.sessions() as session:
            record = session.get(DailyUsage, day.isoformat())
            if record is None:
                return self.limit
            return 0 if record.exhausted else max(0, self.limit - record.neurons)

    def reserve(self, day: date, neurons: float) -> bool:
        if neurons > self.limit:
            return False
        command = insert(DailyUsage).values(day=day.isoformat(), neurons=neurons, exhausted=False)
        update_command = command.on_conflict_do_update(
            index_elements=[DailyUsage.day],
            set_={"neurons": DailyUsage.neurons + neurons},
            where=(~DailyUsage.exhausted) & (DailyUsage.neurons + neurons <= self.limit),
        )
        with self.sessions.begin() as session:
            return session.execute(update_command).rowcount == 1

    def release(self, day: date, neurons: float) -> None:
        with self.sessions.begin() as session:
            session.execute(update(DailyUsage).where(DailyUsage.day == day.isoformat())
                            .values(neurons=DailyUsage.neurons - neurons))

    def mark_exhausted(self, day: date) -> None:
        command = insert(DailyUsage).values(day=day.isoformat(), neurons=0, exhausted=True)
        with self.sessions.begin() as session:
            session.execute(command.on_conflict_do_update(
                index_elements=[DailyUsage.day], set_={"exhausted": True},
            ))


def estimate_runs(remaining: float, neurons: float) -> int | None:
    return floor(remaining / neurons) if neurons else None
