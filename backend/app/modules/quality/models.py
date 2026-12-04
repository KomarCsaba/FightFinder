from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import SourceKind
from app.database.base import Base, TimestampMixin


class DataSource(TimestampMixin, Base):
    """Where a gym's schedule comes from. One adapter per source."""

    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    gym_id: Mapped[int] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    kind: Mapped[SourceKind] = mapped_column(String(20))
    url: Mapped[str | None] = mapped_column(String(1000))
    adapter: Mapped[str | None] = mapped_column(String(120))  # adapter registry key
    # Data-defined adapter (app/collectors/configured.py) when no code adapter exists.
    config: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    # Has the source's terms / robots.txt been reviewed and use permitted?
    usage_permitted: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    last_hash: Mapped[str | None] = mapped_column(String(64))
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[str | None] = mapped_column(String(20))  # PipelineReport.status
    last_report: Mapped[dict | None] = mapped_column(JSON)
    notes: Mapped[str | None] = mapped_column(Text)


class SourceVersion(Base):
    """Immutable snapshot of a parsed source, kept for change history and audits."""

    __tablename__ = "source_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(
        ForeignKey("data_sources.id", ondelete="CASCADE"), index=True
    )
    content_hash: Mapped[str] = mapped_column(String(64))
    parsed: Mapped[list[dict]] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChangeRequest(TimestampMixin, Base):
    """A proposed change to schedule data (from a collector, owner or user report)
    that a moderator must approve when it conflicts with higher-trust data."""

    __tablename__ = "change_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id"))
    gym_id: Mapped[int] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(20))  # create | update | deactivate
    class_template_id: Mapped[int | None] = mapped_column(ForeignKey("class_templates.id"))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reason: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DataReport(TimestampMixin, Base):
    """User-submitted 'this information is wrong' report."""

    __tablename__ = "data_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    gym_id: Mapped[int | None] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"))
    class_template_id: Mapped[int | None] = mapped_column(
        ForeignKey("class_templates.id", ondelete="CASCADE")
    )
    category: Mapped[str] = mapped_column(String(40))  # wrong_time | cancelled | closed | other
    message: Mapped[str] = mapped_column(Text)
    contact_email: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    resolution_note: Mapped[str | None] = mapped_column(Text)
