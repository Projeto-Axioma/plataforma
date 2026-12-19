from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Integer, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Edition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "editions"

    code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="planejada")
    minicursos_vacancies: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    extensivo_vacancies_each: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10
    )
    registration_open: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    exam_open: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    exam_duration_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=180, server_default="180"
    )
    starts_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    ends_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    hours_sheets_spreadsheet_id: Mapped[str | None] = mapped_column(
        String(240), nullable=True
    )
    hours_sheets_tab_name: Mapped[str | None] = mapped_column(
        String(80), nullable=True
    )
    hours_last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
