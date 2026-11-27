from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import DateTime, Text, URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class GenerationRow(Base):
    __tablename__ = "generations"
    id: Mapped[str] = mapped_column(primary_key=True)
    image_name: Mapped[str]
    mime: Mapped[str]
    prompt: Mapped[str] = mapped_column(Text)
    prompt_used: Mapped[str] = mapped_column(Text)
    aspect: Mapped[str]
    model: Mapped[str]
    seed: Mapped[int]
    steps: Mapped[int]
    enhance: Mapped[bool]
    latency_ms: Mapped[int]
    est_cost_usd: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)


def utc_now() -> datetime:
    # SQLite stores these timestamps without an offset. They are always in UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def make_storage(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite+pysqlite", database=str(directory / "img-gen.db")))
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


class DailyUsage(Base):
    __tablename__ = "daily_usage"
    day: Mapped[str] = mapped_column(primary_key=True)
    neurons: Mapped[float]
    exhausted: Mapped[bool] = mapped_column(default=False)


class RateLimitRow(Base):
    __tablename__ = "generation_rate_limits"
    client: Mapped[str] = mapped_column(primary_key=True)
    hour: Mapped[int] = mapped_column(index=True)
    attempts: Mapped[int]
