"""Documentos de matrícula no banco até irem para o Drive.

- `enrollment_document_files`: arquivo que ainda não foi para o Drive.
- `editions.documents_drive_folder_id`: pasta que recebe os documentos.
`enrollment_documents.storage_key` passa a guardar o id do arquivo no Drive. Os valores
antigos são nomes de arquivos no disco do servidor, que o Render apaga a cada deploy: nada
muda neles, mas o documento precisa ser enviado de novo.

O código anterior continua funcionando sobre o esquema novo, então um rollback do deploy
não exige downgrade.

Revision ID: 0015_documentos_no_drive
Revises: 0014_planilha_inscricoes
Create Date: 2026-12-28 18:10:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_documentos_no_drive"
down_revision: str | Sequence[str] | None = "0014_planilha_inscricoes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "enrollment_document_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["enrollment_documents.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id"),
    )
    op.add_column(
        "editions", sa.Column("documents_drive_folder_id", sa.String(length=120), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("editions", "documents_drive_folder_id")
    op.drop_table("enrollment_document_files")
