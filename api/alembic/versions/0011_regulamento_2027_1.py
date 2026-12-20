"""Adapta seleção e inscrição ao Regulamento 2027/1 (v1.1).

Só acrescenta colunas anuláveis (ou com valor padrão no banco); nenhuma linha existente
muda de valor, exceto o nome do curso longo indicado abaixo. O código anterior continua
funcionando sobre o esquema novo, então um rollback do deploy não exige downgrade.

- `applications.regulation_accepted_at` e `applications.guardian_consent_at`: data e hora
  das declarações da inscrição (ciência do Regulamento e, para menores de 18 anos, do
  responsável legal). Inscrições antigas ficam com nulo.
- `applications.include_cr_in_certificate`: o valor padrão no banco passa a ser falso
  (nota no certificado só a pedido, Regulamento, seção 5). Registros existentes mantêm
  o valor que têm.
- `editions.minicurso_draw_seed` e `editions.extensivo_draw_seed`: sementes do sorteio
  de desempate (seção 3.3), gravadas na primeira classificação de cada modalidade.
- Dados: o curso longo "Cálculo com Probabilidade" passa a se chamar "Probabilidade e
  Cálculo" (só o nome; id, slug e caminho no GitHub não mudam). O downgrade desfaz.

Revision ID: 0011_regulamento_2027_1
Revises: 0010_grade_level_ef_8
Create Date: 2026-12-20 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_regulamento_2027_1"
down_revision: str | Sequence[str] | None = "0010_grade_level_ef_8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOME_ANTIGO = "Cálculo com Probabilidade"
NOME_NOVO = "Probabilidade e Cálculo"


def _renomear_curso(de: str, para: str) -> None:
    courses = sa.table("courses", sa.column("name", sa.String))
    op.execute(courses.update().where(courses.c.name == de).values(name=para))


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column("regulation_accepted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("guardian_consent_at", sa.DateTime(timezone=True), nullable=True),
    )
    with op.batch_alter_table("applications") as batch_op:
        batch_op.alter_column(
            "include_cr_in_certificate",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )
    op.add_column("editions", sa.Column("minicurso_draw_seed", sa.String(64), nullable=True))
    op.add_column("editions", sa.Column("extensivo_draw_seed", sa.String(64), nullable=True))
    _renomear_curso(NOME_ANTIGO, NOME_NOVO)


def downgrade() -> None:
    _renomear_curso(NOME_NOVO, NOME_ANTIGO)
    op.drop_column("editions", "extensivo_draw_seed")
    op.drop_column("editions", "minicurso_draw_seed")
    with op.batch_alter_table("applications") as batch_op:
        batch_op.alter_column(
            "include_cr_in_certificate",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.true(),
        )
    op.drop_column("applications", "guardian_consent_at")
    op.drop_column("applications", "regulation_accepted_at")
