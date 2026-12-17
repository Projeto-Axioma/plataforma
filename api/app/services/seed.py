from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.models.edition import Edition
from app.models.selection import Course, CourseModality, ExamQuestion
from app.models.user import AuthProvider, User, UserRole

DEV_SEED_ACCOUNTS: list[tuple[UserRole, str, str]] = [
    (UserRole.ADM, "adm@dev.axioma.example", "ADM Teste (Dev)"),
    (UserRole.SUPERVISOR, "supervisor@dev.axioma.example", "Supervisor Teste (Dev)"),
    (UserRole.MEMBRO, "membro@dev.axioma.example", "Membro Teste (Dev)"),
    (UserRole.ALUNO, "aluno@dev.axioma.example", "Aluno Teste (Dev)"),
    (UserRole.PUBLICO, "publico@dev.axioma.example", "Visitante Teste (Dev)"),
]

DEV_DEFAULT_PASSWORD = "axioma-dev-password"

INITIAL_2027_1_COURSES: list[tuple[str, str, CourseModality, int]] = [
    ("minicursos", "Minicursos de Matemática", CourseModality.MINICURSO, 25),
    ("algebra", "Álgebra", CourseModality.EXTENSIVO, 10),
    ("analise", "Análise", CourseModality.EXTENSIVO, 10),
    (
        "calculo-probabilidade",
        "Cálculo com Probabilidade",
        CourseModality.EXTENSIVO,
        10,
    ),
]

DEV_SEED_QUESTIONS: list[tuple[int, str, dict[str, str], str, float]] = [
    (
        1,
        (
            "Em uma escola, 40 estudantes participam de clubes olímpicos: 24 no clube de Álgebra, "
            "22 no clube de Probabilidade e 8 não participam de nenhum dos dois. "
            "Quantos estudantes participam de ambos os clubes?"
        ),
        {
            "A": "6",
            "B": "10",
            "C": "14",
            "D": "16",
            "E": "18",
        },
        "C",
        2.0,
    ),
    (
        2,
        (
            "Se a função real f satisfaz f(x + 1) = 2f(x) para todo x real e f(0) = 3, "
            "qual é o valor de f(4)?"
        ),
        {
            "A": "24",
            "B": "36",
            "C": "42",
            "D": "48",
            "E": "96",
        },
        "D",
        2.0,
    ),
    (
        3,
        (
            "Quantos números inteiros positivos de três algarismos distintos podem ser "
            "formados utilizando apenas os dígitos {1, 2, 3, 4, 5}?"
        ),
        {
            "A": "20",
            "B": "40",
            "C": "60",
            "D": "100",
            "E": "125",
        },
        "C",
        2.0,
    ),
    (
        4,
        (
            "Ao lançar dois dados honestos de 6 faces, qual é a probabilidade de a soma "
            "das faces superiores ser igual a 9?"
        ),
        {
            "A": "1/12",
            "B": "1/9",
            "C": "1/6",
            "D": "5/36",
            "E": "2/9",
        },
        "B",
        2.0,
    ),
    (
        5,
        (
            "Considere a afirmação: 'Se todo aluno aprovado entregou o termo, então há "
            "pelo menos um termo validado.' Qual alternativa representa a negação lógica "
            "dessa afirmação?"
        ),
        {
            "A": "Nenhum aluno aprovado entregou o termo e há termo validado.",
            "B": "Todo aluno aprovado entregou o termo e não há nenhum termo validado.",
            "C": "Algum aluno aprovado não entregou o termo e não há termo validado.",
            "D": "Se não há termo validado, nenhum aluno foi aprovado.",
            "E": "Todo aluno aprovado não entregou o termo.",
        },
        "B",
        2.0,
    ),
]


async def seed_initial_edition(db: AsyncSession) -> Edition:
    result = await db.execute(select(Edition).where(Edition.code == "2027.1"))
    edition = result.scalar_one_or_none()
    if edition is None:
        edition = Edition(
            code="2027.1",
            title="Ciclo 2027.1 — Projeto Axioma",
            status="inscricoes_abertas",
            minicursos_vacancies=25,
            extensivo_vacancies_each=10,
            registration_open=True,
            exam_open=True,
            exam_duration_minutes=180,
        )
        db.add(edition)
        await db.flush()
    return edition


async def seed_initial_courses(db: AsyncSession, edition: Edition) -> None:
    for slug, name, modality, capacity in INITIAL_2027_1_COURSES:
        existing = await db.execute(
            select(Course).where(
                Course.edition_id == edition.id,
                Course.slug == slug,
            )
        )
        if existing.scalar_one_or_none() is None:
            db.add(
                Course(
                    edition_id=edition.id,
                    slug=slug,
                    name=name,
                    modality=modality,
                    capacity=capacity,
                    is_active=True,
                )
            )


async def seed_dev_exam_questions(db: AsyncSession, edition: Edition) -> None:
    existing = await db.execute(
        select(ExamQuestion.id).where(ExamQuestion.edition_id == edition.id).limit(1)
    )
    if existing.scalar_one_or_none() is not None:
        return

    for order_index, statement, options_json, correct_option, points in DEV_SEED_QUESTIONS:
        db.add(
            ExamQuestion(
                edition_id=edition.id,
                order_index=order_index,
                statement=statement,
                options_json=options_json,
                correct_option=correct_option,
                points=points,
                is_annulled=False,
                is_published=True,
            )
        )


async def seed_dev_users(db: AsyncSession, settings: Settings) -> None:
    if not settings.dev_bypass_enabled:
        return

    password_digest = hash_password(DEV_DEFAULT_PASSWORD)
    for role, email, full_name in DEV_SEED_ACCOUNTS:
        existing = await db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none() is None:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    password_hash=password_digest,
                    role=role,
                    auth_provider=AuthProvider.LOCAL,
                    is_active=True,
                )
            )


async def ensure_initial_data(db: AsyncSession, settings: Settings) -> None:
    edition = await seed_initial_edition(db)
    await seed_initial_courses(db, edition)
    await seed_dev_users(db, settings)
    if settings.dev_bypass_enabled:
        await seed_dev_exam_questions(db, edition)
    await db.commit()
