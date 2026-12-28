import io
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    ExamAttempt,
    GradeLevel,
    SchoolType,
)
from app.models.user import UserRole
from tests.application_payload import HOME_AND_SATURDAYS

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


def _image_bytes(image_format: str) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (4, 4), (30, 90, 160)).save(output, format=image_format)
    return output.getvalue()


VALID_PNG = _image_bytes("PNG")
VALID_JPEG = _image_bytes("JPEG")


async def _register_candidate(
    client: AsyncClient, email: str, full_name: str
) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": "senha-candidato-123",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["user"]


async def _login(client: AsyncClient, email: str, password: str = "senha-candidato-123") -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text


async def _dev_login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _set_exam_open(db_session: AsyncSession, is_open: bool) -> None:
    """A prova nasce fechada no seed; os testes do fluxo a abrem direto no banco."""
    edition = (
        await db_session.execute(select(Edition).where(Edition.code == "2027.1"))
    ).scalar_one()
    edition.exam_open = is_open
    await db_session.commit()


async def test_application_validation_choices_minor_guardian_and_reingresso(
    client: AsyncClient,
) -> None:
    await _register_candidate(client, "cand.valid@exemplo.org", "Candidato Validação")

    info = await client.get("/api/v1/selection/current")
    assert info.status_code == 200
    data = info.json()
    assert data["edition"]["code"] == "2027.1"
    courses = data["courses"]
    extensivos = [c for c in courses if c["modality"] == "extensivo"]
    assert len(extensivos) == 3

    # 1ª e 2ª opção iguais deve falhar (422)
    dup_choices = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "extensivo",
            "is_returning_student": False,
            "first_choice_course_id": extensivos[0]["id"],
            "second_choice_course_id": extensivos[0]["id"],
            "school_name": "CEFET-RJ",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "2_em",
            "birth_date": "2006-05-10",
            "accepts_regulation": True,
            "guardian_consent": True,
        },
    )
    assert dup_choices.status_code == 422

    # Menor de 18 sem responsável deve falhar (422)
    minor_missing_guardian = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "extensivo",
            "is_returning_student": False,
            "first_choice_course_id": extensivos[0]["id"],
            "second_choice_course_id": extensivos[1]["id"],
            "school_name": "Colégio Pedro II",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "1_em",
            "birth_date": "2012-03-15",
            "accepts_regulation": True,
            "guardian_consent": True,
        },
    )
    assert minor_missing_guardian.status_code == 422

    # Reingresso menor de 18 com responsável válido deve passar (201)
    ok_reingresso = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "extensivo",
            "is_returning_student": True,
            "first_choice_course_id": extensivos[2]["id"],
            "second_choice_course_id": extensivos[0]["id"],
            "school_name": "Colégio Pedro II",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "1_em",
            "birth_date": "2012-03-15",
            "accepts_regulation": True,
            "guardian_consent": True,
            "guardian_name": "Responsável Fictício",
            "guardian_email": "responsavel@exemplo.org",
            "previous_edition_note": "Concluiu 2026.2 em Álgebra",
        },
    )
    assert ok_reingresso.status_code == 201, ok_reingresso.text
    created = ok_reingresso.json()
    assert created["is_returning_student"] is True
    assert created["status"] == "inscrito"

    # Reingressante não pode iniciar prova on-line (400)
    exam_start = await client.post("/api/v1/exams/attempts/start")
    assert exam_start.status_code == 400


async def test_exam_flow_no_answer_leak_resume_save_submit_and_annulment_regrade(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _set_exam_open(db_session, True)
    await _register_candidate(client, "cand.prova@exemplo.org", "Candidato Prova")
    info = (await client.get("/api/v1/selection/current")).json()
    extensivos = [c for c in info["courses"] if c["modality"] == "extensivo"]

    apply_resp = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "extensivo",
            "is_returning_student": False,
            "first_choice_course_id": extensivos[0]["id"],
            "second_choice_course_id": extensivos[1]["id"],
            "school_name": "CIEP Teste",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "3_em",
            "birth_date": "2005-08-20",
            "accepts_regulation": True,
            "guardian_consent": True,
        },
    )
    assert apply_resp.status_code == 201

    # Iniciar prova: nenhuma questão expõe correct_option
    start_resp = await client.post("/api/v1/exams/attempts/start")
    assert start_resp.status_code == 200, start_resp.text
    state = start_resp.json()
    assert state["attempt"]["status"] == "em_andamento"
    assert state["remaining_seconds"] > 0
    assert len(state["questions"]) == 5
    for q in state["questions"]:
        assert "correct_option" not in q

    q1, q2, q3, q4, q5 = state["questions"]

    # Acerta q1 ("C") e q2 ("D"); erra q3 ("A", gabarito "C"); deixa q4 e q5 em branco
    for q, opt in [(q1, "C"), (q2, "D"), (q3, "A")]:
        save_resp = await client.put(
            f"/api/v1/exams/attempts/me/answers/{q['id']}",
            json={"selected_option": opt},
        )
        assert save_resp.status_code == 200

    # Retomar idempotente preserva respostas já salvas
    resume_resp = await client.post("/api/v1/exams/attempts/start")
    assert resume_resp.status_code == 200
    assert len(resume_resp.json()["answers"]) == 3

    # Enviar prova -> 2 acertos * 2.0 pts = 4.0 pts, mas a nota só aparece ao
    # candidato depois que o resultado for publicado.
    submit_resp = await client.post("/api/v1/exams/attempts/me/submit")
    assert submit_resp.status_code == 200
    submitted = submit_resp.json()
    assert submitted["attempt"]["status"] == "corrigida"
    assert submitted["attempt"]["score"] is None
    assert submitted["results_published"] is False

    # Alterar resposta após envio falha com 409
    late_save = await client.put(
        f"/api/v1/exams/attempts/me/answers/{q4['id']}",
        json={"selected_option": "B"},
    )
    assert late_save.status_code == 409

    # ADM vê a nota corrigida (4.0) antes da publicação
    await _dev_login(client, UserRole.ADM)
    adm_list = await client.get("/api/v1/admin/selection/applications")
    assert adm_list.status_code == 200
    graded = next(
        item for item in adm_list.json()["items"] if item["user_email"] == "cand.prova@exemplo.org"
    )
    assert graded["exam_score"] == 4.0

    # ADM anula q3 (onde candidato havia errado) -> nota sobe para 6.0!
    annul_resp = await client.patch(
        f"/api/v1/admin/selection/questions/{q3['id']}",
        json={"is_annulled": True},
    )
    assert annul_resp.status_code == 200
    assert annul_resp.json()["is_annulled"] is True
    assert annul_resp.json()["regraded_attempts"] == 1

    # ADM fecha a prova e publica o resultado
    edition_id = info["edition"]["id"]
    close_resp = await client.patch(
        f"/api/v1/admin/selection/editions/{edition_id}", json={"exam_open": False}
    )
    assert close_resp.status_code == 200, close_resp.text
    publish_resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition_id}/results",
        json={"published": True},
    )
    assert publish_resp.status_code == 200, publish_resp.text
    assert publish_resp.json()["results_published"] is True

    # Confirma nota recalculada no histórico do candidato depois da publicação
    await _login(client, "cand.prova@exemplo.org")
    me_after = await client.get("/api/v1/exams/attempts/me")
    assert me_after.status_code == 200
    assert me_after.json()["attempt"]["score"] == 6.0
    app_after = await client.get("/api/v1/selection/applications/me")
    assert app_after.json()["application"]["exam_score"] == 6.0


async def test_exam_auto_submit_when_timer_expires(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _set_exam_open(db_session, True)
    await _register_candidate(client, "cand.expira@exemplo.org", "Candidato Tempo")
    apply_resp = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "minicurso",
            "is_returning_student": False,
            "school_name": "Escola Estadual",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "2_em",
            "birth_date": "2006-01-12",
            "accepts_regulation": True,
            "guardian_consent": True,
        },
    )
    assert apply_resp.status_code == 201

    start_resp = await client.post("/api/v1/exams/attempts/start")
    assert start_resp.status_code == 200
    q1 = start_resp.json()["questions"][0]
    attempt_id = UUID(start_resp.json()["attempt"]["id"])

    await client.put(
        f"/api/v1/exams/attempts/me/answers/{q1['id']}",
        json={"selected_option": "C"},
    )

    # Simula expiração no banco
    att = (
        await db_session.execute(select(ExamAttempt).where(ExamAttempt.id == attempt_id))
    ).scalar_one()
    att.expires_at = att.started_at - timedelta(minutes=1)
    await db_session.commit()

    late_resp = await client.put(
        f"/api/v1/exams/attempts/me/answers/{q1['id']}",
        json={"selected_option": "A"},
    )
    assert late_resp.status_code == 409

    state_after = await client.get("/api/v1/exams/attempts/me")
    assert state_after.status_code == 200
    assert state_after.json()["attempt"]["status"] == "corrigida"
    # Nota oculta ao candidato até a publicação; no banco, a correção valeu 2.0.
    assert state_after.json()["attempt"]["score"] is None
    await db_session.refresh(att)
    assert att.score == 2.0


async def test_ranking_draw_at_cutoff_and_returning_approval(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    edition = (
        await db_session.execute(select(Edition).where(Edition.code == "2027.1"))
    ).scalar_one()
    courses = list(
        (
            await db_session.execute(
                select(Course).where(
                    Course.edition_id == edition.id,
                    Course.modality == CourseModality.EXTENSIVO,
                )
            )
        )
        .scalars()
        .all()
    )
    # Ajusta capacidade para 2 por extensivo (total 6) para testar empate e balanceamento.
    for course in courses:
        course.capacity = 2
    await db_session.commit()

    # Cria 7 candidatos extensivos escolhendo todos c0 como 1ª opção e c1 como 2ª opção
    # Scores: 10, 9, 8, 7, 6, 5, 5 -> 6º e 7º empatam em 5 na nota de corte!
    c0, c1, c2 = courses[0], courses[1], courses[2]
    scores = [10.0, 9.0, 8.0, 7.0, 6.0, 5.0, 5.0]
    for idx, score in enumerate(scores):
        user_info = await _register_candidate(
            client, f"ext{idx}@exemplo.org", f"Extensivo {idx}"
        )
        db_session.add(
            Application(
                edition_id=edition.id,
                user_id=UUID(user_info["id"]),
                modality=CourseModality.EXTENSIVO,
                is_returning_student=False,
                first_choice_course_id=c0.id,
                second_choice_course_id=c1.id,
                school_name="Escola Teste",
                school_type=SchoolType.PUBLICA,
                grade_level=GradeLevel.EM_2,
                birth_date=edition.starts_at or __import__("datetime").date(2005, 4, 10),
                status=ApplicationStatus.INSCRITO,
                exam_score=score,
            )
        )

    # Cria 1 candidato reingressante (não compete nas vagas regulares)
    re_user = await _register_candidate(
        client, "reingressante@exemplo.org", "Egresso Axioma"
    )
    re_app = Application(
        edition_id=edition.id,
        user_id=UUID(re_user["id"]),
        modality=CourseModality.EXTENSIVO,
        is_returning_student=True,
        first_choice_course_id=c0.id,
        second_choice_course_id=c2.id,
        school_name="Escola Egressa",
        school_type=SchoolType.PUBLICA,
        grade_level=GradeLevel.EM_3,
        birth_date=__import__("datetime").date(2005, 1, 20),
        status=ApplicationStatus.INSCRITO,
    )
    db_session.add(re_app)
    await db_session.commit()
    await db_session.refresh(re_app)

    await _dev_login(client, UserRole.ADM)
    run_resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/run-ranking",
        json={},
    )
    assert run_resp.status_code == 200, run_resp.text
    summary = run_resp.json()
    # Regulamento 3.3: o empate no corte é decidido por sorteio e ninguém passa das
    # 6 vagas; um dos dois empatados em 5 vai para a lista de espera.
    assert summary["convocados_extensivo"] == 6
    assert summary["lista_espera"] == 1
    assert "ties_included" not in summary
    assert summary["course_allocations"][c0.slug] == 2
    assert summary["course_allocations"][c1.slug] == 2
    assert summary["course_allocations"][c2.slug] == 2

    # ADM aprova reingressante em vaga adicional sem depender da prova
    approve_re = await client.patch(
        f"/api/v1/admin/selection/applications/{re_app.id}",
        json={"status": "convocado", "assigned_course_id": str(c0.id)},
    )
    assert approve_re.status_code == 200
    assert approve_re.json()["status"] == "convocado"
    assert approve_re.json()["assigned_course_id"] == str(c0.id)


async def test_enrollment_uploads_security_review_and_publico_to_aluno_promotion(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    cand = await _register_candidate(
        client, "cand.matricula@exemplo.org", "Candidata Matrícula"
    )
    other = await _register_candidate(
        client, "outro.usuario@exemplo.org", "Outro Curioso"
    )
    assert cand["role"] == "PUBLICO"

    info = (await client.get("/api/v1/selection/current")).json()
    mini_course = next(c for c in info["courses"] if c["modality"] == "minicurso")

    await _login(client, "cand.matricula@exemplo.org")
    apply_resp = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "minicurso",
            "is_returning_student": False,
            "school_name": "IFRJ",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "2_em",
            "birth_date": "2006-07-07",
            "accepts_regulation": True,
            "guardian_consent": True,
        },
    )
    assert apply_resp.status_code == 201
    app_id = apply_resp.json()["id"]

    # Antes de convocar, upload deve ser bloqueado (403)
    pre_upload = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "identidade"},
        files={"file": ("id.pdf", VALID_PDF, "application/pdf")},
    )
    assert pre_upload.status_code == 403

    # ADM convoca candidata
    await _dev_login(client, UserRole.ADM)
    conv_resp = await client.patch(
        f"/api/v1/admin/selection/applications/{app_id}",
        json={"status": "convocado", "assigned_course_id": mini_course["id"]},
    )
    assert conv_resp.status_code == 200

    # Enquanto o resultado não é publicado, a candidata não vê a convocação nem a
    # turma, e o envio responde como para quem não foi convocado.
    await _login(client, "cand.matricula@exemplo.org")
    hidden = (await client.get("/api/v1/selection/applications/me")).json()["application"]
    assert hidden["status"] == "inscrito"
    assert hidden["assigned_course_id"] is None
    assert hidden["assigned_course_name"] is None
    hidden_enrollment = (await client.get("/api/v1/enrollments/me")).json()["application"]
    assert hidden_enrollment["status"] == "inscrito"
    assert hidden_enrollment["assigned_course_id"] is None
    early_upload = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "identidade"},
        files={"file": ("id.pdf", VALID_PDF, "application/pdf")},
    )
    assert early_upload.status_code == 403
    assert early_upload.json()["detail"] == pre_upload.json()["detail"]

    await _dev_login(client, UserRole.ADM)
    publish_now = await client.post(
        f"/api/v1/admin/selection/editions/{info['edition']['id']}/results",
        json={"published": True},
    )
    assert publish_now.status_code == 200
    await _login(client, "cand.matricula@exemplo.org")
    shown = (await client.get("/api/v1/selection/applications/me")).json()["application"]
    assert shown["status"] == "convocado"
    assert shown["assigned_course_id"] == mini_course["id"]

    # Candidata testa upload inválido (magic bytes falsificados e tamanho excedido)
    fake_pdf = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "identidade"},
        files={"file": ("evil.pdf", b"#!/bin/sh\necho pwned\n", "application/pdf")},
    )
    assert fake_pdf.status_code == 400

    oversized = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "identidade"},
        files={
            "file": (
                "huge.pdf",
                b"%PDF-1.4\n" + b"0" * (test_settings.max_upload_bytes + 5),
                "application/pdf",
            )
        },
    )
    assert oversized.status_code == 413

    # Envia os 3 documentos válidos (PDF, PNG, JPEG), inclusive com path traversal no nome original
    up1 = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "identidade"},
        files={"file": ("../../etc/rg.pdf", VALID_PDF, "application/pdf")},
    )
    assert up1.status_code == 200, up1.text
    doc1 = up1.json()
    assert doc1["original_filename"] == "rg.pdf"
    assert "storage_key" not in doc1

    up2 = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "comprovante_escolar"},
        files={"file": ("declaracao.png", VALID_PNG, "image/png")},
    )
    assert up2.status_code == 200

    up3 = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "termo_aceite"},
        files={"file": ("termo.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert up3.status_code == 200
    doc3 = up3.json()

    # Garante que storage privado existe fora de public/
    stored_files = list((Path(test_settings.upload_dir) / "enrollments").glob("*"))
    assert len(stored_files) == 3

    # Download cross-user e não autenticado bloqueados
    await _login(client, other["email"])
    cross_dl = await client.get(f"/api/v1/enrollments/documents/{doc1['id']}/download")
    assert cross_dl.status_code == 403

    await client.post("/api/v1/auth/logout")
    anon_dl = await client.get(f"/api/v1/enrollments/documents/{doc1['id']}/download")
    assert anon_dl.status_code == 401

    # MEMBRO não baixa documento de matrícula (só ADM, R3)
    await _dev_login(client, UserRole.MEMBRO)
    member_dl = await client.get(f"/api/v1/enrollments/documents/{doc1['id']}/download")
    assert member_dl.status_code == 403

    # ADM revisa documentos: marca pendência no termo, aprova os outros
    await _dev_login(client, UserRole.ADM)
    dl_ok = await client.get(f"/api/v1/enrollments/documents/{doc1['id']}/download")
    assert dl_ok.status_code == 200
    assert dl_ok.headers["x-content-type-options"] == "nosniff"
    assert dl_ok.content == VALID_PDF

    # Pendência sem observação deve falhar (422)
    bad_review = await client.patch(
        f"/api/v1/admin/enrollments/documents/{doc3['id']}",
        json={"review_status": "pendencia_correcao"},
    )
    assert bad_review.status_code == 422

    # Aprova doc1 e doc2; sinaliza pendência em doc3
    assert (
        await client.patch(
            f"/api/v1/admin/enrollments/documents/{doc1['id']}",
            json={"review_status": "aprovado"},
        )
    ).status_code == 200
    assert (
        await client.patch(
            f"/api/v1/admin/enrollments/documents/{up2.json()['id']}",
            json={"review_status": "aprovado"},
        )
    ).status_code == 200
    assert (
        await client.patch(
            f"/api/v1/admin/enrollments/documents/{doc3['id']}",
            json={
                "review_status": "pendencia_correcao",
                "review_note": "Assinatura ilegível na página.",
            },
        )
    ).status_code == 200

    # Confirmar matrícula antes dos 3 aprovados falha (400)
    early_confirm = await client.post(
        f"/api/v1/admin/enrollments/{app_id}/confirm"
    )
    assert early_confirm.status_code == 400

    # Candidata reenvia o termo corrigido -> arquivo antigo deve ser substituído
    await _login(client, "cand.matricula@exemplo.org")
    reupload = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "termo_aceite"},
        files={"file": ("termo_assinado.pdf", VALID_PDF, "application/pdf")},
    )
    assert reupload.status_code == 200
    assert reupload.json()["review_status"] == "pendente"
    stored_after_reupload = list(
        (Path(test_settings.upload_dir) / "enrollments").glob("*")
    )
    assert len(stored_after_reupload) == 3

    # ADM aprova doc3 e confirma matrícula -> perfil PUBLICO vira ALUNO!
    await _dev_login(client, UserRole.ADM)
    assert (
        await client.patch(
            f"/api/v1/admin/enrollments/documents/{reupload.json()['id']}",
            json={"review_status": "aprovado"},
        )
    ).status_code == 200

    confirm_resp = await client.post(f"/api/v1/admin/enrollments/{app_id}/confirm")
    assert confirm_resp.status_code == 200, confirm_resp.text
    confirmed = confirm_resp.json()
    assert confirmed["application"]["status"] == "matriculado"
    assert confirmed["application"]["user_role"] == "ALUNO"

    # Verifica que candidata agora loga como ALUNO
    await _login(client, "cand.matricula@exemplo.org")
    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "ALUNO"

    # Auditoria registrada
    audit_res = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "enrollment.confirmed")
    )
    assert audit_res.scalar_one_or_none() is not None


async def test_rbac_selection_and_enrollment_routes(client: AsyncClient) -> None:
    await _dev_login(client, UserRole.PUBLICO)
    assert (await client.get("/api/v1/admin/selection/applications")).status_code == 403
    assert (await client.get("/api/v1/admin/selection/questions")).status_code == 403
    assert (await client.get("/api/v1/admin/enrollments")).status_code == 403

    await _dev_login(client, UserRole.ALUNO)
    assert (await client.get("/api/v1/admin/selection/applications")).status_code == 403
    assert (await client.get("/api/v1/admin/enrollments")).status_code == 403

    # MEMBRO não vê a fila de matrícula (dados pessoais e documentos: só ADM)
    await _dev_login(client, UserRole.MEMBRO)
    assert (await client.get("/api/v1/admin/enrollments")).status_code == 403

    # SUPERVISOR pode ler inscrições, mas não altera questões/classificação/matrícula
    await _dev_login(client, UserRole.SUPERVISOR)
    assert (await client.get("/api/v1/admin/selection/applications")).status_code == 200
    assert (await client.get("/api/v1/admin/selection/questions")).status_code == 403
    assert (await client.get("/api/v1/admin/enrollments")).status_code == 403
