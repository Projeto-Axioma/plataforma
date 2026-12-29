from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Integer, String, false, true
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
    # Quando o ADM encerrou as inscrições pela última vez; volta a nulo se ele as reabre.
    # Com `registration_open` falso, distingue "já encerraram" de "ainda não abriram".
    registration_closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Padrão seguro: a prova nasce fechada e o ADM a abre quando o caderno estiver pronto.
    exam_open: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # Janela absoluta da prova (opcional): fora dela não se inicia nem se salva resposta,
    # e nenhuma tentativa termina depois de `exam_ends_at`.
    exam_starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    exam_ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Nota e classificação só chegam ao candidato depois que o ADM publica o resultado.
    results_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # Haverá prova em cada modalidade? (Regulamento, seção 3.3.) Decidido no servidor e
    # gravado quando o ADM encerra as inscrições; nulo enquanto não há decisão (aí vale
    # a regra conservadora: há prova).
    minicurso_exam_required: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    extensivo_exam_required: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # Sementes do sorteio de desempate (Regulamento, seção 3.3), uma por modalidade:
    # geradas na primeira classificação e guardadas, para que reexecutar a
    # classificação dê a mesma ordem e qualquer pessoa possa refazer o sorteio.
    minicurso_draw_seed: Mapped[str | None] = mapped_column(String(64), nullable=True)
    extensivo_draw_seed: Mapped[str | None] = mapped_column(String(64), nullable=True)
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
    # Espelho das inscrições em uma planilha restrita à coordenação.
    applications_sheets_spreadsheet_id: Mapped[str | None] = mapped_column(
        String(240), nullable=True
    )
    applications_last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Pasta de um drive compartilhado que recebe os documentos de matrícula.
    documents_drive_folder_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
