from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.models.academic import (
    Assessment,
    AssessmentKind,
    AttendanceMethod,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    CourseMaterial,
    Grade,
    MaterialCategory,
    SessionStatus,
)
from app.models.base import utc_now
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    ExamQuestion,
    GradeLevel,
    SchoolType,
)
from app.models.user import AuthProvider, User, UserRole

DEV_SEED_ACCOUNTS: list[tuple[UserRole, str, str]] = [
    (UserRole.ADM, "adm@dev.axioma.example", "ADM Teste (Dev)"),
    (UserRole.SUPERVISOR, "supervisor@dev.axioma.example", "Supervisor Teste (Dev)"),
    (UserRole.MEMBRO, "membro@dev.axioma.example", "Membro Teste (Dev)"),
    (UserRole.ALUNO, "aluno@dev.axioma.example", "Aluno Teste (Dev)"),
    (UserRole.PUBLICO, "publico@dev.axioma.example", "Visitante Teste (Dev)"),
]

DEV_DEFAULT_PASSWORD = "axioma-dev-password"

INITIAL_2027_1_COURSES: list[tuple[str, str, CourseModality, int, str]] = [
    ("minicursos", "Minicursos de Matemática", CourseModality.MINICURSO, 25, "Minicursos"),
    ("algebra", "Álgebra", CourseModality.EXTENSIVO, 10, "Extensivos/Algebra"),
    ("analise", "Análise", CourseModality.EXTENSIVO, 10, "Extensivos/Analise"),
    (
        "calculo-probabilidade",
        "Cálculo com Probabilidade",
        CourseModality.EXTENSIVO,
        10,
        "Extensivos/Calculo-com-Probabilidade",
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
            # A prova nasce fechada em qualquer ambiente; o ADM abre pelo painel.
            exam_open=False,
            exam_duration_minutes=180,
        )
        db.add(edition)
        await db.flush()
    return edition


async def seed_initial_courses(db: AsyncSession, edition: Edition) -> dict[str, Course]:
    courses_by_slug: dict[str, Course] = {}
    for slug, name, modality, capacity, github_path in INITIAL_2027_1_COURSES:
        existing = await db.execute(
            select(Course).where(
                Course.edition_id == edition.id,
                Course.slug == slug,
            )
        )
        course = existing.scalar_one_or_none()
        if course is None:
            course = Course(
                edition_id=edition.id,
                slug=slug,
                name=name,
                modality=modality,
                capacity=capacity,
                is_active=True,
                github_path=github_path,
                sheets_tab_name="Axioma",
            )
            db.add(course)
            await db.flush()
        elif not course.github_path:
            course.github_path = github_path
        courses_by_slug[slug] = course
    return courses_by_slug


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


async def seed_dev_users(db: AsyncSession, settings: Settings) -> dict[str, User]:
    users_by_email: dict[str, User] = {}
    if not settings.dev_bypass_enabled:
        return users_by_email

    password_digest = hash_password(DEV_DEFAULT_PASSWORD)
    for role, email, full_name in DEV_SEED_ACCOUNTS:
        existing = await db.execute(select(User).where(User.email == email))
        user = existing.scalar_one_or_none()
        if user is None:
            user = User(
                email=email,
                full_name=full_name,
                password_hash=password_digest,
                role=role,
                auth_provider=AuthProvider.LOCAL,
                is_active=True,
            )
            db.add(user)
            await db.flush()
        users_by_email[email] = user
    return users_by_email


async def seed_dev_academic_data(
    db: AsyncSession,
    edition: Edition,
    courses_by_slug: dict[str, Course],
    users_by_email: dict[str, User],
) -> None:
    calc_course = courses_by_slug.get("calculo-probabilidade")
    mini_course = courses_by_slug.get("minicursos")
    aluno = users_by_email.get("aluno@dev.axioma.example")
    membro = users_by_email.get("membro@dev.axioma.example")
    if calc_course is None or aluno is None:
        return

    existing_app = await db.execute(
        select(Application).where(
            Application.edition_id == edition.id,
            Application.user_id == aluno.id,
        )
    )
    if existing_app.scalar_one_or_none() is None:
        # Vincula aluno seed como matriculado por vaga adicional (não afeta contagem de corte).
        db.add(
            Application(
                edition_id=edition.id,
                user_id=aluno.id,
                modality=CourseModality.EXTENSIVO,
                is_returning_student=True,
                first_choice_course_id=calc_course.id,
                second_choice_course_id=courses_by_slug["algebra"].id
                if "algebra" in courses_by_slug
                else None,
                assigned_course_id=calc_course.id,
                school_name="Colégio de Demonstração (Dev)",
                school_type=SchoolType.PUBLICA,
                grade_level=GradeLevel.EM_2,
                birth_date=date(2009, 4, 12),
                guardian_name="Responsável Demonstração",
                guardian_email="responsavel@dev.axioma.example",
                status=ApplicationStatus.MATRICULADO,
                include_cr_in_certificate=False,
            )
        )
        await db.flush()

    existing_sessions = await db.execute(
        select(ClassSession.id).where(ClassSession.course_id == calc_course.id).limit(1)
    )
    if existing_sessions.scalar_one_or_none() is None:
        s1 = ClassSession(
            course_id=calc_course.id,
            session_date=date(2027, 3, 6),
            topic="Encontro 1 — Introdução à Probabilidade e Contagem",
            status=SessionStatus.ENCERRADA,
            created_by_id=membro.id if membro else None,
        )
        s2 = ClassSession(
            course_id=calc_course.id,
            session_date=date(2027, 3, 13),
            topic="Encontro 2 — Probabilidade Condicional e Independência",
            status=SessionStatus.ABERTA,
            created_by_id=membro.id if membro else None,
        )
        db.add_all([s1, s2])
        await db.flush()

        db.add(
            AttendanceRecord(
                session_id=s1.id,
                student_user_id=aluno.id,
                status=AttendanceStatus.PRESENTE,
                method=AttendanceMethod.MANUAL,
                recorded_by_id=membro.id if membro else None,
            )
        )

    existing_assessments = await db.execute(
        select(Assessment.id).where(Assessment.course_id == calc_course.id).limit(1)
    )
    if existing_assessments.scalar_one_or_none() is None:
        a1 = Assessment(
            course_id=calc_course.id,
            title="Lista 1",
            kind=AssessmentKind.LISTA,
            weight=1.0,
            max_score=10.0,
            question_count=0,
            due_date=date(2027, 3, 13),
            answer_key_url="https://github.com/Projeto-Axioma/aulas/tree/main/Extensivos/Calculo-com-Probabilidade",
            answer_key_released=True,
        )
        a2 = Assessment(
            course_id=calc_course.id,
            title="Prova 1",
            kind=AssessmentKind.PROVA,
            weight=2.0,
            max_score=10.0,
            question_count=0,
            due_date=date(2027, 4, 3),
            answer_key_url="https://github.com/Projeto-Axioma/aulas/tree/main/Extensivos/Calculo-com-Probabilidade/Testes",
            answer_key_released=False,
        )
        db.add_all([a1, a2])
        await db.flush()

        db.add(
            Grade(
                assessment_id=a1.id,
                student_user_id=aluno.id,
                score=8.5,
                question_scores_json={},
                feedback="Boa argumentação na questão de contagem.",
                updated_by_id=membro.id if membro else None,
            )
        )

    existing_materials = await db.execute(
        select(CourseMaterial.id).where(CourseMaterial.course_id == calc_course.id).limit(1)
    )
    if existing_materials.scalar_one_or_none() is None:
        db.add_all(
            [
                CourseMaterial(
                    course_id=calc_course.id,
                    title="Notas de Aula 01 — Princípio da Inclusão-Exclusão",
                    category=MaterialCategory.NOTA_AULA,
                    github_path="Extensivos/Calculo-com-Probabilidade/Notas-de-Aulas/aula01.pdf",
                    external_url="https://github.com/Projeto-Axioma/aulas/tree/main/Extensivos/Calculo-com-Probabilidade",
                    is_released=True,
                    released_at=utc_now(),
                    created_by_id=membro.id if membro else None,
                ),
                CourseMaterial(
                    course_id=calc_course.id,
                    title="Gabarito Comentado — Prova 1",
                    category=MaterialCategory.GABARITO,
                    github_path="Extensivos/Calculo-com-Probabilidade/Testes/gabarito_p1.pdf",
                    external_url="https://github.com/Projeto-Axioma/aulas/tree/main/Extensivos/Calculo-com-Probabilidade",
                    is_released=False,
                    released_at=None,
                    created_by_id=membro.id if membro else None,
                ),
            ]
        )

    if mini_course is not None:
        existing_mini_assess = await db.execute(
            select(Assessment.id).where(Assessment.course_id == mini_course.id).limit(1)
        )
        if existing_mini_assess.scalar_one_or_none() is None:
            db.add(
                Assessment(
                    course_id=mini_course.id,
                    title="Teste 1",
                    kind=AssessmentKind.TESTE,
                    weight=1.0,
                    max_score=10.0,
                    question_count=4,
                    due_date=date(2027, 3, 20),
                    answer_key_released=False,
                )
            )


async def ensure_initial_data(db: AsyncSession, settings: Settings) -> None:
    edition = await seed_initial_edition(db)
    courses_by_slug = await seed_initial_courses(db, edition)
    users_by_email = await seed_dev_users(db, settings)
    if settings.dev_bypass_enabled:
        await seed_dev_exam_questions(db, edition)
        await seed_dev_academic_data(db, edition, courses_by_slug, users_by_email)
    await db.commit()
