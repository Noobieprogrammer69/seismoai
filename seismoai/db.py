import hashlib
import json
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, Index, String, Text, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import DATABASE_URL, utcnow


class Base(DeclarativeBase):
    pass


class EarthquakeEvent(Base):
    __tablename__ = "earthquakes"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime, index=True)
    updated: Mapped[datetime] = mapped_column(DateTime)
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    depth: Mapped[float | None] = mapped_column(Float, nullable=True)
    magnitude: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    magnitude_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    place: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(40), default="USGS")
    url: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), default="")
    event_type: Mapped[str] = mapped_column(String(80), default="earthquake")
    raw_hash: Mapped[str] = mapped_column(String(64))
    quality: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (Index("ix_event_space_time", "latitude", "longitude", "time"),)


class SourceRecord(Base):
    __tablename__ = "source_records"
    id: Mapped[str] = mapped_column(String(180), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(100), index=True)
    provider: Mapped[str] = mapped_column(String(40))
    received_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    payload: Mapped[dict] = mapped_column(JSON)


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="running")
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    report: Mapped[dict] = mapped_column(JSON)
    artifact_path: Mapped[str] = mapped_column(Text)


class Forecast(Base):
    __tablename__ = "forecasts"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    model_version: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSON)
    digest: Mapped[str] = mapped_column(String(64))


class ProspectiveResult(Base):
    __tablename__ = "prospective_results"
    forecast_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    result: Mapped[dict] = mapped_column(JSON)


class ForecastVerification(Base):
    __tablename__ = "forecast_verifications"
    forecast_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    catalog_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    result: Mapped[dict] = mapped_column(JSON)


class CompetitionProtocol(Base):
    __tablename__ = "competition_protocols"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    payload: Mapped[dict] = mapped_column(JSON)


class CompetitionForecast(Base):
    __tablename__ = "competition_forecasts"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    protocol_id: Mapped[str] = mapped_column(String(64), index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime)
    valid_from: Mapped[datetime] = mapped_column(DateTime, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (Index("uq_competition_window", "protocol_id", "valid_from", unique=True),)


class CompetitionVerification(Base):
    __tablename__ = "competition_verifications"
    forecast_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    catalog_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    result: Mapped[dict] = mapped_column(JSON)


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30} if DATABASE_URL.startswith("sqlite") else {},
    pool_pre_ping=True,
)
if DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def sqlite_config(connection, _):
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")


Session = sessionmaker(engine, expire_on_commit=False)


@contextmanager
def session():
    with Session() as db:
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise


def initialize():
    Base.metadata.create_all(engine)
    if engine.dialect.name == "sqlite":
        with engine.begin() as con:
            for table in (
                "forecasts",
                "forecast_verifications",
                "competition_protocols",
                "competition_forecasts",
                "competition_verifications",
            ):
                for operation in ("UPDATE", "DELETE"):
                    con.execute(
                        text(
                            f"CREATE TRIGGER IF NOT EXISTS {table}_no_{operation.lower()} BEFORE {operation} ON {table} BEGIN SELECT RAISE(ABORT, 'Forecast archive is immutable'); END"
                        )
                    )


def digest_json(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str, allow_nan=False).encode()
    ).hexdigest()
