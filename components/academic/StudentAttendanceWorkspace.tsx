"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import { ATTENDANCE_STATUS_META } from "@/lib/academic-labels";
import {
  ApiError,
  getMyAttendance,
  qrCheckin,
  type StudentAttendanceMeResponse,
} from "@/lib/api";

function StudentAttendanceContent() {
  const searchParams = useSearchParams();
  const urlToken = searchParams.get("token");

  const [attendance, setAttendance] =
    useState<StudentAttendanceMeResponse | null>(null);
  const [shortCode, setShortCode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadMyAttendance = useCallback(async () => {
    try {
      const data = await getMyAttendance();
      setAttendance(data);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar sua frequência.",
      );
    }
  }, []);

  useEffect(() => {
    let active = true;
    getMyAttendance()
      .then((data) => {
        if (active) setAttendance(data);
      })
      .catch((error) => {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Erro ao consultar frequência.",
        );
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleTokenCheckin() {
    if (!urlToken) return;
    setFeedback(null);
    setErrorMessage(null);
    setSubmitting(true);
    try {
      const updated = await qrCheckin({ token: urlToken });
      setAttendance(updated);
      setFeedback("Presença confirmada pelo QR Code!");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível validar o QR Code.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleShortCodeSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!shortCode.trim()) return;
    setFeedback(null);
    setErrorMessage(null);
    setSubmitting(true);
    try {
      const updated = await qrCheckin({ short_code: shortCode.trim() });
      setAttendance(updated);
      setShortCode("");
      setFeedback("Presença registrada com sucesso!");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError ? error.message : "Código inválido ou expirado.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      {urlToken && (
        <section className="rounded-tr-[2rem] border border-primary/40 bg-primary/12 p-6">
          <p className="text-sm font-semibold text-secondary">
            QR Code detectado na URL
          </p>
          <p className="mt-1 text-sm text-text/85">
            Confirme sua presença na aula de hoje clicando no botão abaixo.
          </p>
          <button
            type="button"
            disabled={submitting}
            onClick={handleTokenCheckin}
            className="font-display mt-4 rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-medium text-white hover:bg-text disabled:opacity-55 transition-colors"
          >
            {submitting
              ? "Registrando presença..."
              : "Confirmar check-in por QR agora"}
          </button>
        </section>
      )}

      {feedback && (
        <div
          role="status"
          className="rounded-tr-[1.25rem] border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      <form
        onSubmit={handleShortCodeSubmit}
        className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
      >
        <h2 className="font-display text-xl font-semibold text-text">
          Digitar código exibido na projeção
        </h2>
        <p className="mt-1 text-sm text-secondary">
          Check-in em sala
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <input
            id="qr-short-code"
            aria-label="Código curto da aula"
            type="text"
            maxLength={12}
            required
            value={shortCode}
            onChange={(event) => setShortCode(event.target.value.toUpperCase())}
            placeholder="Ex.: A7K9P2"
            className="w-44 rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3.5 py-2.5 text-sm font-semibold text-secondary"
          />
          <button
            type="submit"
            disabled={submitting}
            className="font-display rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-text disabled:opacity-55"
          >
            {submitting ? "Registrando..." : "Registrar presença"}
          </button>
          <button
            type="button"
            onClick={loadMyAttendance}
            className="font-display rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3.5 py-2.5 text-sm font-medium text-secondary hover:border-secondary transition-colors"
          >
            Atualizar histórico
          </button>
        </div>
      </form>

      {attendance &&
        (attendance.courses.length === 0 ? (
          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 text-sm text-text/75">
            Você ainda não possui vínculo ativo em uma turma nesta edição.
          </section>
        ) : (
          attendance.courses.map((course) => (
            <section
              key={course.course_id}
              className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
            >
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-4">
                <div>
                  <h2 className="font-display text-2xl font-semibold text-text">
                    {course.course_name}
                  </h2>
                  <p className="mt-1 text-sm text-secondary">
                    Frequência individual · Régua mínima 75%
                  </p>
                </div>
                <div className="text-right">
                  <p className="font-display text-3xl font-semibold text-secondary">
                    {course.frequency_pct.toFixed(1)}%
                  </p>
                  <span
                    className={`mt-1 inline-flex rounded-tl-[0.6rem] border px-3 py-0.5 text-sm font-medium ${
                      course.eligible_certificate
                        ? "border-computacao/40 bg-computacao/15 text-secondary"
                        : "border-fisica/35 bg-fisica/10 text-fisica"
                    }`}
                  >
                    {course.eligible_certificate
                      ? "Elegível ao certificado"
                      : "Frequência abaixo de 75%"}
                  </span>
                </div>
              </div>

              <div className="mt-4 h-2.5 w-full overflow-hidden bg-surface">
                <div
                  className={`h-full ${
                    course.eligible_certificate ? "bg-computacao" : "bg-fisica"
                  }`}
                  style={{ width: `${Math.min(100, course.frequency_pct)}%` }}
                />
              </div>

              {course.dropout_alert && (
                <div
                  role="status"
                  className="mt-4 rounded-tr-[1.25rem] border border-dados bg-dados/20 px-4 py-3 text-sm font-medium text-secondary"
                >
                  Atenção: foram registradas 2 faltas seguidas. Caso precise
                  justificar ausências, procure a equipe do projeto.
                </div>
              )}

              <ul className="mt-5 divide-y divide-secondary/10">
                {course.sessions.map((item) => {
                  const statusMeta = item.attendance_status
                    ? ATTENDANCE_STATUS_META[item.attendance_status]
                    : null;
                  return (
                    <li
                      key={item.session_id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
                    >
                      <div>
                        <p className="font-semibold text-secondary">
                          {item.topic}
                        </p>
                        <p className="text-sm text-text/70">
                          {item.session_date} ·{" "}
                          {item.session_status === "aberta"
                            ? "Chamada aberta"
                            : "Chamada encerrada"}
                        </p>
                      </div>
                      {statusMeta ? (
                        <span
                          className={`rounded-tl-[0.6rem] border px-3 py-0.5 text-sm font-medium ${statusMeta.badgeClass}`}
                        >
                          {statusMeta.label}
                        </span>
                      ) : (
                        <span className="rounded-tl-[0.6rem] border border-secondary/20 bg-surface px-3 py-0.5 text-sm text-secondary/75">
                          Aguardando marcação
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        ))}
    </div>
  );
}

export default function StudentAttendanceWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO"]}
      friso={0}
      title="Check-in por QR Code e Frequência"
      subtitle="Confirme sua presença aos sábados com o QR Code projetado em sala e acompanhe sua elegibilidade mínima de 75%."
    >
      {() => <StudentAttendanceContent />}
    </PortalSectionFrame>
  );
}
