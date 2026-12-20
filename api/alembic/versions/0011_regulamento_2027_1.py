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
- `applications.wants_both_courses` (padrão falso no banco): cursar a 1ª e a 2ª opção de
  curso longo ao mesmo tempo (seção 3.2).
- `applications.assigned_second_course_id`: segundo curso longo de quem ganhou vaga nas
  duas opções ou do reingressante convocado em dois cursos (seções 3.4 e 3.7).
- `editions.minicurso_exam_required` e `editions.extensivo_exam_required`: se haverá
  prova em cada modalidade (seção 3.3), gravado ao encerrar as inscrições. Nulo em
  todas as edições existentes, o que mantém a regra antiga (há prova).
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
    op.add_column(
        "applications",
        sa.Column(
            "wants_both_courses", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    with op.batch_alter_table("applications") as batch_op:
        batch_op.add_column(
            sa.Column("assigned_second_course_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_applications_assigned_second_course",
            "courses",
            ["assigned_second_course_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.add_column("editions", sa.Column("minicurso_exam_required", sa.Boolean(), nullable=True))
    op.add_column("editions", sa.Column("extensivo_exam_required", sa.Boolean(), nullable=True))
    op.add_column("editions", sa.Column("minicurso_draw_seed", sa.String(64), nullable=True))
    op.add_column("editions", sa.Column("extensivo_draw_seed", sa.String(64), nullable=True))
    _renomear_curso(NOME_ANTIGO, NOME_NOVO)


def downgrade() -> None:
    _renomear_curso(NOME_NOVO, NOME_ANTIGO)
    op.drop_column("editions", "extensivo_draw_seed")
    op.drop_column("editions", "minicurso_draw_seed")
    op.drop_column("editions", "extensivo_exam_required")
    op.drop_column("editions", "minicurso_exam_required")
    with op.batch_alter_table("applications") as batch_op:
        batch_op.drop_constraint("fk_applications_assigned_second_course", type_="foreignkey")
        batch_op.drop_column("assigned_second_course_id")
    op.drop_column("applications", "wants_both_courses")
    with op.batch_alter_table("applications") as batch_op:
        batch_op.alter_column(
            "include_cr_in_certificate",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.true(),
        )
    op.drop_column("applications", "guardian_consent_at")
    op.drop_column("applications", "regulation_accepted_at")
