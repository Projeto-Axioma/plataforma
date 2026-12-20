import uuid
from datetime import date, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import hash_password
from app.models.academic import (
    Assessment,
    AssessmentKind,
    AttendanceMethod,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    Grade,
    SessionStatus,
)
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.operations import (
    ExtensionActivityCategory,
    ExtensionHourLog,
    TaskCategory,
    TaskPriority,
    TaskStatus,
    TeamTask,
)
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import AuthProvider, User, UserRole
from app.services.selection_helpers import get_current_edition


async def _login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _create_user(
    session: AsyncSession,
    *,
    email: str,
    full_name: str,
    role: UserRole,
    is_active: bool = True,
) -> User:
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password("axioma-test-123"),
        role=role,
        auth_provider=AuthProvider.LOCAL
        if role in (UserRole.PUBLICO, UserRole.ALUNO)
        else AuthProvider.GOOGLE,
        is_active=is_active,
    )
    session.add(user)
    await session.flush()
    return user


async def test_analytics_and_audit_rbac(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/analytics/dashboard")).status_code == 401
    assert (await client.get("/api/v1/analytics/report.csv")).status_code == 401
    assert (await client.get("/api/v1/admin/audit-logs")).status_code == 401

    for forbidden_role in (UserRole.PUBLICO, UserRole.ALUNO, UserRole.MEMBRO):
        await _login(client, forbidden_role)
        assert (await client.get("/api/v1/analytics/dashboard")).status_code == 403
        assert (await client.get("/api/v1/analytics/report.csv")).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs")).status_code == 403

    await _login(client, UserRole.SUPERVISOR)
    assert (await client.get("/api/v1/analytics/dashboard")).status_code == 200
    assert (await client.get("/api/v1/analytics/report.csv")).status_code == 200
    assert (await client.get("/api/v1/admin/audit-logs")).status_code == 403

    await _login(client, UserRole.ADM)
    assert (await client.get("/api/v1/analytics/dashboard")).status_code == 200
    assert (await client.get("/api/v1/admin/audit-logs")).status_code == 200


async def test_dashboard_metrics_u_shape_zero_pii_and_csv_audit(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    adm = await _login(client, UserRole.ADM)
    adm_id = uuid.UUID(adm["id"])

    student_pii = [
        ("Aluna Sigilosa Alfa", "alfa.sigilosa@estudante.example"),
        ("Aluno Sigiloso Beta", "beta.sigiloso@estudante.example"),
        ("Aluna Sigilosa Gama", "gama.sigilosa@estudante.example"),
        ("Aluno Sigiloso Delta", "delta.sigiloso@estudante.example"),
        ("Candidato Desistente Epsilon", "epsilon.desistente@estudante.example"),
        ("Candidata Convocada Zeta", "zeta.convocada@estudante.example"),
        ("Aluno Passado Omega", "omega.passado@estudante.example"),
    ]

    async with db_session_factory() as session:
        default_edition = await get_current_edition(session)
        default_edition_code = default_edition.code

        past_edition = Edition(
            code="2026.2",
            title="Edição Histórica 2026.2",
            status="encerrada",
        )
        active_edition = Edition(
            code="2027.2",
            title="Ciclo de Verificação 2027.2",
            status="inscricoes_abertas",
        )
        session.add_all([past_edition, active_edition])
        await session.flush()

        past_course = Course(
            edition_id=past_edition.id,
            slug="2026-matematica",
            name="Matemática Olímpica 2026.2",
            modality=CourseModality.EXTENSIVO,
            capacity=10,
            is_active=True,
        )
        active_course_m = Course(
            edition_id=active_edition.id,
            slug="dash-minicurso-u",
            name="+Turma Análise Polarizada",
            modality=CourseModality.MINICURSO,
            capacity=25,
            is_active=True,
        )
        active_course_e = Course(
            edition_id=active_edition.id,
            slug="dash-extensivo-clean",
            name="Curso Longo de Combinatória",
            modality=CourseModality.EXTENSIVO,
            capacity=10,
            is_active=True,
        )
        session.add_all([past_course, active_course_m, active_course_e])
        await session.flush()

        active_staff = await _create_user(
            session,
            email="docente.ativo@impatech.edu.br",
            full_name="=Docente Formula Ativa",
            role=UserRole.MEMBRO,
            is_active=True,
        )
        former_staff = await _create_user(
            session,
            email="ex.membro@impatech.edu.br",
            full_name="Ex-Monitor Histórico",
            role=UserRole.MEMBRO,
            is_active=False,
        )

        students: list[User] = []
        for idx, (full_name, email) in enumerate(student_pii):
            role = UserRole.ALUNO if idx < 4 or idx == 6 else UserRole.PUBLICO
            students.append(
                await _create_user(
                    session,
                    email=email,
                    full_name=full_name,
                    role=role,
                    is_active=True,
                )
            )

        # 2027.1 applications (4 matriculados em MINICURSO, 1 desistente, 1 convocado em EXTENSIVO)
        apps_spec = [
            (
                students[0],
                CourseModality.MINICURSO,
                SchoolType.PUBLICA,
                GradeLevel.EM_1,
                False,
                ApplicationStatus.MATRICULADO,
                active_course_m.id,
            ),
            (
                students[1],
                CourseModality.MINICURSO,
                SchoolType.PUBLICA,
                GradeLevel.EM_2,
                False,
                ApplicationStatus.MATRICULADO,
                active_course_m.id,
            ),
            (
                students[2],
                CourseModality.MINICURSO,
                SchoolType.PRIVADA,
                GradeLevel.EM_3,
                True,
                ApplicationStatus.MATRICULADO,
                active_course_m.id,
            ),
            (
                students[3],
                CourseModality.MINICURSO,
                SchoolType.PUBLICA,
                GradeLevel.EF_9,
                False,
                ApplicationStatus.MATRICULADO,
                active_course_m.id,
            ),
            (
                students[4],
                CourseModality.MINICURSO,
                SchoolType.PRIVADA,
                GradeLevel.EM_1,
                False,
                ApplicationStatus.DESISTENTE,
                None,
            ),
            (
                students[5],
                CourseModality.EXTENSIVO,
                SchoolType.PUBLICA,
                GradeLevel.EM_2,
                True,
                ApplicationStatus.CONVOCADO,
                None,
            ),
        ]
        for student, mod, sch, grd, returning, app_status, assigned_id in apps_spec:
            session.add(
                Application(
                    edition_id=active_edition.id,
                    user_id=student.id,
                    modality=mod,
                    school_name="Escola Estadual Exemplo",
                    school_type=sch,
                    grade_level=grd,
                    birth_date=date(2010, 5, 10),
                    is_returning_student=returning,
                    first_choice_course_id=assigned_id or active_course_e.id,
                    assigned_course_id=assigned_id,
                    status=app_status,
                )
            )

        # Past edition application & outcomes
        session.add(
            Application(
                edition_id=past_edition.id,
                user_id=students[6].id,
                modality=CourseModality.EXTENSIVO,
                school_name="Colégio Histórico",
                school_type=SchoolType.PUBLICA,
                grade_level=GradeLevel.EM_3,
                birth_date=date(2009, 3, 12),
                is_returning_student=False,
                first_choice_course_id=past_course.id,
                assigned_course_id=past_course.id,
                status=ApplicationStatus.MATRICULADO,
            )
        )

        # 4 closed class sessions in active_course_m
        # s0: 4/4, s1: 3/4, s2: 3/4, s3: 2/4 -> student3 gets 1/4 = 25% (dropout alert!)
        sessions_list: list[ClassSession] = []
        for idx in range(4):
            cs = ClassSession(
                course_id=active_course_m.id,
                session_date=date(2027, 4, 3) + timedelta(days=7 * idx),
                topic=f"Encontro {idx + 1}",
                status=SessionStatus.ENCERRADA,
                created_by_id=adm_id,
            )
            session.add(cs)
            sessions_list.append(cs)

        past_session = ClassSession(
            course_id=past_course.id,
            session_date=date(2026, 9, 5),
            topic="Encontro Único",
            status=SessionStatus.ENCERRADA,
            created_by_id=adm_id,
        )
        session.add(past_session)
        await session.flush()

        # Attendance matrix:
        # student0: 4/4 (100%), student1: 4/4 (100%),
        # student2: P,P,J,F (66,7% pela regra P/(P+F)), student3: J,F,F,F (0%, alerta)
        matrix = [
            [
                AttendanceStatus.PRESENTE,
                AttendanceStatus.PRESENTE,
                AttendanceStatus.PRESENTE,
                AttendanceStatus.JUSTIFICADA,
            ],
            [
                AttendanceStatus.PRESENTE,
                AttendanceStatus.PRESENTE,
                AttendanceStatus.PRESENTE,
                AttendanceStatus.FALTA,
            ],
            [
                AttendanceStatus.PRESENTE,
                AttendanceStatus.PRESENTE,
                AttendanceStatus.JUSTIFICADA,
                AttendanceStatus.FALTA,
            ],
            [
                AttendanceStatus.PRESENTE,
                AttendanceStatus.PRESENTE,
                AttendanceStatus.FALTA,
                AttendanceStatus.FALTA,
            ],
        ]
        for s_idx, cs in enumerate(sessions_list):
            for st_idx in range(4):
                session.add(
                    AttendanceRecord(
                        session_id=cs.id,
                        student_user_id=students[st_idx].id,
                        status=matrix[s_idx][st_idx],
                        method=AttendanceMethod.MANUAL,
                        recorded_by_id=adm_id,
                    )
                )

        session.add(
            AttendanceRecord(
                session_id=past_session.id,
                student_user_id=students[6].id,
                status=AttendanceStatus.PRESENTE,
                method=AttendanceMethod.MANUAL,
                recorded_by_id=adm_id,
            )
        )

        # Assessments & U-shaped grades: [1.0, 1.5, 9.0, 9.5]
        assessment = Assessment(
            course_id=active_course_m.id,
            title="Avaliação Diagnóstica",
            kind=AssessmentKind.PROVA,
            weight=1.0,
            max_score=10.0,
        )
        past_assessment = Assessment(
            course_id=past_course.id,
            title="Prova Final 2026.2",
            kind=AssessmentKind.PROVA,
            weight=1.0,
            max_score=10.0,
        )
        session.add_all([assessment, past_assessment])
        await session.flush()

        for st_idx, score in enumerate((1.0, 1.5, 9.0, 9.5)):
            session.add(
                Grade(
                    assessment_id=assessment.id,
                    student_user_id=students[st_idx].id,
                    score=score,
                    updated_by_id=adm_id,
                )
            )
        session.add(
            Grade(
                assessment_id=past_assessment.id,
                student_user_id=students[6].id,
                score=7.5,
                updated_by_id=adm_id,
            )
        )

        # Extension hours including inactive staff & historical edition
        session.add_all(
            [
                ExtensionHourLog(
                    edition_id=active_edition.id,
                    member_id=active_staff.id,
                    category=ExtensionActivityCategory.AULA,
                    hours=6.5,
                    activity_date=date(2027, 4, 3),
                    recorded_by_id=adm_id,
                ),
                ExtensionHourLog(
                    edition_id=active_edition.id,
                    member_id=former_staff.id,
                    category=ExtensionActivityCategory.MONITORIA,
                    hours=4.0,
                    activity_date=date(2027, 4, 10),
                    recorded_by_id=adm_id,
                ),
                ExtensionHourLog(
                    edition_id=past_edition.id,
                    member_id=former_staff.id,
                    category=ExtensionActivityCategory.ADMINISTRATIVO,
                    hours=12.0,
                    activity_date=date(2026, 9, 5),
                    recorded_by_id=adm_id,
                ),
            ]
        )

        # Tasks: 1 completed, 1 open overdue, 1 open future
        session.add_all(
            [
                TeamTask(
                    edition_id=active_edition.id,
                    title="Concluir calendário",
                    category=TaskCategory.ADMINISTRATIVO_CIE,
                    status=TaskStatus.CONCLUIDO,
                    priority=TaskPriority.MEDIA,
                    due_date=date.today() - timedelta(days=5),
                    created_by_id=adm_id,
                ),
                TeamTask(
                    edition_id=active_edition.id,
                    title="Contatar faltantes",
                    category=TaskCategory.ACOMPANHAMENTO,
                    status=TaskStatus.A_FAZER,
                    priority=TaskPriority.ALTA,
                    due_date=date.today() - timedelta(days=1),
                    created_by_id=adm_id,
                ),
                TeamTask(
                    edition_id=active_edition.id,
                    title="Revisar próxima aula",
                    category=TaskCategory.AULAS_EMENTAS,
                    status=TaskStatus.EM_ANDAMENTO,
                    priority=TaskPriority.MEDIA,
                    due_date=date.today() + timedelta(days=10),
                    created_by_id=adm_id,
                ),
            ]
        )

        # Extra MCP audit row to test channel filter
        session.add(
            AuditLog(
                actor_id=adm_id,
                channel="mcp",
                action="mcp.query_summary",
                target="2027.1",
                metadata_json={"source": "test-suite"},
            )
        )
        await session.commit()

        active_edition_id = str(active_edition.id)
        past_edition_id = str(past_edition.id)
        active_course_m_id = str(active_course_m.id)

    # 1. Verify default edition_id=None resolves active edition (2027.1)
    await _login(client, UserRole.SUPERVISOR)
    default_dash = await client.get("/api/v1/analytics/dashboard")
    assert default_dash.status_code == 200, default_dash.text
    assert default_dash.json()["edition"]["code"] == default_edition_code

    # 2. Verify full analytics metrics on isolated cohort edition (2027.2)
    dash_resp = await client.get(
        f"/api/v1/analytics/dashboard?edition_id={active_edition_id}"
    )
    assert dash_resp.status_code == 200, dash_resp.text
    payload = dash_resp.json()

    assert payload["edition"]["code"] == "2027.2"
    kpis = payload["kpis"]
    assert kpis["total_applicants"] == 6
    assert kpis["total_convoked"] == 5  # 4 matriculados + 1 convocado
    assert kpis["total_enrolled"] == 4
    assert kpis["total_dropouts_explicit"] == 1
    # Regulamento 4.2: P/(P+F), sem as justificadas. Alunos: 100%, 100%, 66,7% (P,P,J,F)
    # e 0% (J,F,F,F): só os dois primeiros alcançam 75%.
    assert kpis["eligible_certificate_count"] == 2
    assert kpis["dropout_alert_count"] == 1  # 25%
    # Taxa agregada também sem justificadas: presenças 4+4+2+0 = 10, faltas 0+0+1+3 = 4.
    assert kpis["attendance_rate_pct"] == 71.4  # 10 / 14
    assert kpis["total_extension_hours"] == 10.5
    assert kpis["tasks_completed"] == 1
    assert kpis["tasks_open"] == 2
    assert kpis["tasks_overdue"] == 1

    # Panel 1: com 4 alunos avaliados (menos de 5) média, mediana, desvio, faixas e o
    # alerta de polarização não são divulgados (KEY-05). Os cálculos para grupos maiores
    # são conferidos em test_analytics_privacy.py.
    grades = payload["grades"]
    assert grades["sample_size"] == 4
    assert grades["suppressed"] is True
    assert grades["mean"] is None
    assert grades["median"] is None
    assert grades["stddev"] is None
    assert grades["u_shape_alert"] is False
    assert grades["buckets"] == []
    assert kpis["grade_average"] is None
    assert kpis["grade_median"] is None
    assert kpis["grade_stddev"] is None

    # Panel 2: Attendance evolution
    attendance = payload["attendance"]
    assert attendance["threshold_pct"] == 75.0
    assert attendance["sessions_held"] == 4
    assert attendance["eligible_count"] == 2
    assert attendance["dropout_alert_count"] == 1
    assert [pt["attendance_pct"] for pt in attendance["by_session"]] == [
        100.0,
        75.0,
        75.0,
        50.0,
    ]

    # Panel 3: Funnel & demographics
    stages_map = {st["key"]: st["count"] for st in payload["funnel"]["stages"]}
    assert stages_map == {
        "inscritos": 6,
        "convocados": 5,
        "matriculados": 4,
        "frequencia_minima": 2,
    }
    entry_map = {s["key"]: s["count"] for s in payload["funnel"]["entry_type"]}
    assert entry_map == {"ingressante": 4, "reingressante": 2}

    # Panel 4: Extension hours preserving inactive member
    ext = payload["extension_hours"]
    assert ext["total_hours"] == 10.5
    assert ext["total_logs"] == 2
    assert ext["active_members_count"] == 1
    by_member_names = {m["member_name"]: m for m in ext["by_member"]}
    assert by_member_names["Ex-Monitor Histórico"]["is_active"] is False
    assert by_member_names["Ex-Monitor Histórico"]["total_hours"] == 4.0

    # Panel 5: Historical editions comparison (chronological: 2026.2 < 2027.1 < 2027.2)
    cmp_codes = [item["code"] for item in payload["editions_comparison"]]
    assert cmp_codes.index("2026.2") < cmp_codes.index("2027.1") < cmp_codes.index("2027.2")
    cmp_2026 = next(i for i in payload["editions_comparison"] if i["code"] == "2026.2")
    assert cmp_2026["applicants_count"] == 1
    assert cmp_2026["enrolled_count"] == 1
    assert cmp_2026["eligible_count"] == 1
    assert cmp_2026["retention_pct"] == 100.0
    # Um único aluno com nota: a média da edição seria a nota dele.
    assert cmp_2026["avg_grade"] is None
    assert cmp_2026["total_extension_hours"] == 12.0

    # 2. Filter by modality & course & 404 checks
    ext_resp = await client.get(
        f"/api/v1/analytics/dashboard?edition_id={active_edition_id}&modality=extensivo"
    )
    assert ext_resp.status_code == 200
    assert ext_resp.json()["kpis"]["total_applicants"] == 1
    assert ext_resp.json()["kpis"]["total_enrolled"] == 0

    course_resp = await client.get(
        f"/api/v1/analytics/dashboard?edition_id={active_edition_id}&course_id={active_course_m_id}"
    )
    assert course_resp.status_code == 200
    assert course_resp.json()["kpis"]["total_enrolled"] == 4

    past_resp = await client.get(
        f"/api/v1/analytics/dashboard?edition_id={past_edition_id}"
    )
    assert past_resp.status_code == 200
    assert past_resp.json()["edition"]["code"] == "2026.2"

    assert (
        await client.get(f"/api/v1/analytics/dashboard?edition_id={uuid.uuid4()}")
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/analytics/dashboard?course_id={uuid.uuid4()}")
    ).status_code == 404

    # 3. Export CSV report & verify formula sanitization + zero student PII + audit entry
    csv_resp = await client.get(
        f"/api/v1/analytics/report.csv?edition_id={active_edition_id}"
    )
    assert csv_resp.status_code == 200
    assert csv_resp.headers["content-type"].startswith("text/csv")
    csv_text = csv_resp.content.decode("utf-8")
    assert csv_text.startswith("\ufeff")
    assert "'=Docente Formula Ativa" in csv_text
    assert "'+Turma Análise Polarizada" in csv_text

    # Zero student PII across dashboard JSON and CSV
    for s_name, s_email in student_pii:
        assert s_name not in dash_resp.text
        assert s_email not in dash_resp.text
        assert s_name not in csv_text
        assert s_email not in csv_text

    # 4. Audit logs endpoint as ADM: verify export audit, channel filter, action search & pagination
    await _login(client, UserRole.ADM)
    audit_all = await client.get("/api/v1/admin/audit-logs?limit=2&offset=0")
    assert audit_all.status_code == 200, audit_all.text
    audit_data = audit_all.json()
    assert audit_data["total"] >= 2
    assert len(audit_data["items"]) == 2
    assert "mcp" in audit_data["available_channels"]

    audit_export = await client.get(
        "/api/v1/admin/audit-logs?action=report_csv_exported"
    )
    assert audit_export.status_code == 200
    export_items = audit_export.json()["items"]
    assert len(export_items) == 1
    assert export_items[0]["action"] == "analytics.report_csv_exported"
    assert export_items[0]["target"] == "2027.2"
    assert export_items[0]["actor_role"] == "SUPERVISOR"

    audit_mcp = await client.get("/api/v1/admin/audit-logs?channel=mcp")
    assert audit_mcp.status_code == 200
    assert len(audit_mcp.json()["items"]) == 1
    assert audit_mcp.json()["items"][0]["action"] == "mcp.query_summary"

    async with db_session_factory() as session:
        rows = (
            await session.execute(
                select(AuditLog).where(AuditLog.action == "analytics.report_csv_exported")
            )
        ).scalars().all()
        assert len(rows) == 1
