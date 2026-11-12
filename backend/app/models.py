from datetime import datetime, timezone
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Service(Base):
    __tablename__ = "services"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]


class Policy(Base):
    __tablename__ = "policies"
    id: Mapped[str] = mapped_column(primary_key=True)
    service_id: Mapped[str] = mapped_column(ForeignKey("services.id"))
    metadata_json: Mapped[dict] = mapped_column(JSON)


class PolicyVersion(Base):
    __tablename__ = "policy_versions"
    __table_args__ = (UniqueConstraint("policy_id", "version_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    policy_id: Mapped[str] = mapped_column(ForeignKey("policies.id"))
    version_id: Mapped[str] = mapped_column(String)
    content_hash: Mapped[str]
    document: Mapped[dict] = mapped_column(JSON)
    original_content: Mapped[str] = mapped_column(Text)


class ChangeEvent(Base):
    __tablename__ = "change_events"
    id: Mapped[str] = mapped_column(primary_key=True)
    policy_id: Mapped[str] = mapped_column(ForeignKey("policies.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    report: Mapped[dict] = mapped_column(JSON)


class ChangeItem(Base):
    __tablename__ = "change_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("change_events.id"))
    change_id: Mapped[str]
    evidence: Mapped[dict] = mapped_column(JSON)


class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    id: Mapped[str] = mapped_column(primary_key=True)
    cache_key: Mapped[str] = mapped_column(unique=True)
    policy_id: Mapped[str] = mapped_column(ForeignKey("policies.id"))
    record: Mapped[dict] = mapped_column(JSON)
    inputs: Mapped[dict] = mapped_column(JSON)
    attempts: Mapped[list] = mapped_column(JSON)
