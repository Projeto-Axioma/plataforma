"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import { ATTENDANCE_STATUS_META } from "@/lib/academic-labels";
import {
  ApiError,
  getMyAttendance,
  qrCheckin,
  type StudentAttendanceMeResponse,
} from "@/lib/api";

/**
 * Token do QR na URL. O QR leva o token no fragmento (`#token=`), que o
 * navegador não envia ao servidor nem aparece nos logs de acesso. `?token=`
 * ainda é aceito para QR gerados antes desta mudança.
 */
function readTokenFromUrl(): string | null {
  if (typeof window === "undefined") return null;
  const url = new URL(window.location.href);
  const fragment = new URLSearchParams(url.hash.replace(/^#/, ""));
  const token = (fragment.get("token") ?? url.searchParams.get("token") ?? "")
    .trim();
  return token.length > 0 && token.length <= 128 ? token : null;
}

/** Apaga o token do endereço, sem recarregar, para não ficar no histórico. */
function clearTokenFromUrl(): void {
  const url = new URL(window.location.href);
  const fragment = new URLSearchParams(url.hash.replace(/^#/, ""));
  if (!fragment.has("token") && !url.searchParams.has("token")) return;
  fragment.delete("token");
  url.searchParams.delete("token");
  const rest = fragment.toString();
  url.hash = rest ? `#${rest}` : "";
  window.history.replaceState(
    window.history.state,
    "",
    `${url.pathname}${url.search}${url.hash}`,
  );
}

function StudentAttendanceContent({ urlToken }: { urlToken: string | null }) {
  const [tokenUsed, setTokenUsed] = useState(false);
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
      setTokenUsed(true);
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
      {urlToken && !tokenUsed && (
        <section className="rounded-2xl border border-primary/40 bg-primary/12 p-6">
          <p className="font-mono text-xs font-semibold uppercase tracking-wider text-secondary">
            QR Code detectado na URL
          </p>
          <p className="mt-1 text-sm text-text/85">
            Confirme sua presença na aula de hoje clicando no botão abaixo. O
            código do QR vale por poucos minutos: se ele expirar, escaneie o QR
            projetado de novo ou digite o código curto.
          </p>
          <button
            type="button"
            disabled={submitting}
            onClick={handleTokenCheckin}
            className="mt-4 rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white hover:bg-primary disabled:opacity-55"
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
          className="rounded-xl border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="rounded-xl border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      <form
        onSubmit={handleShortCodeSubmit}
        className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm"
      >
        <p className="font-mono text-xs uppercase tracking-wider text-primary">
          Check-in em sala
        </p>
        <h2 className="mt-1 font-display text-xl font-bold text-secondary">
          Digitar código exibido na projeção
        </h2>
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
            className="w-44 rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 font-mono text-sm font-bold tracking-widest text-secondary uppercase"
          />
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary disabled:opacity-55"
          >
            {submitting ? "Registrando..." : "Registrar presença"}
          </button>
          <button
            type="button"
            onClick={loadMyAttendance}
            className="rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-xs font-semibold text-secondary hover:border-primary"
          >
            Atualizar histórico
          </button>
        </div>
      </form>

      {attendance &&
        (attendance.courses.length === 0 ? (
          <section className="rounded-2xl border border-secondary/15 bg-surface p-6 text-sm text-text/75">
            Você ainda não possui vínculo ativo em uma turma nesta edição.
          </section>
        ) : (
          attendance.courses.map((course) => (
            <section
              key={course.course_id}
              className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm"
            >
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-4">
                <div>
                  <p className="font-mono text-xs uppercase tracking-wider text-primary">
                    Frequência individual · Régua mínima 75%
                  </p>
                  <h2 className="mt-1 font-display text-2xl font-bold text-secondary">
                    {course.course_name}
                  </h2>
                </div>
                <div className="text-right">
                  <p className="font-display text-3xl font-bold text-secondary">
                    {course.frequency_pct.toFixed(1)}%
                  </p>
                  <span
                    className={`mt-1 inline-flex rounded-full border px-3 py-0.5 font-mono text-xs font-semibold ${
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

              <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-background">
                <div
                  className={`h-full rounded-full ${
                    course.eligible_certificate ? "bg-computacao" : "bg-fisica"
                  }`}
                  style={{ width: `${Math.min(100, course.frequency_pct)}%` }}
                />
              </div>

              {course.dropout_alert && (
                <div
                  role="status"
                  className="mt-4 rounded-xl border border-dados bg-dados/20 px-4 py-3 text-xs font-medium text-secondary"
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
                        <p className="font-mono text-xs text-text/70">
                          {item.session_date} ·{" "}
                          {item.session_status === "aberta"
                            ? "Chamada aberta"
                            : "Chamada encerrada"}
                        </p>
                      </div>
                      {statusMeta ? (
                        <span
                          className={`rounded-full border px-3 py-0.5 font-mono text-xs font-semibold ${statusMeta.badgeClass}`}
                        >
                          {statusMeta.label}
                        </span>
                      ) : (
                        <span className="rounded-full border border-secondary/20 bg-background px-3 py-0.5 font-mono text-xs text-secondary/75">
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
  // O token é lido ao montar (o conteúdo só aparece depois de carregar a sessão no
  // navegador, então o HTML do servidor não depende dele), e apagado da URL logo em
  // seguida, antes de esperar a sessão.
  const [urlToken, setUrlToken] = useState(readTokenFromUrl);

  useEffect(() => {
    clearTokenFromUrl();
    // Escanear outro QR com a página já aberta só troca o fragmento (#token=...), sem
    // recarregar: lê o token novo e apaga o endereço de novo.
    function handleHashChange() {
      const next = readTokenFromUrl();
      if (next === null) return;
      setUrlToken(next);
      clearTokenFromUrl();
    }
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO"]}
      eyebrow="Bloco 2C · Área do Aluno"
      title="Check-in por QR Code e Frequência"
      subtitle="Confirme sua presença aos sábados com o QR Code projetado em sala e acompanhe sua elegibilidade mínima de 75%."
    >
      {/* key: um token novo recomeça a tela (token usado, avisos e erros do código anterior). */}
      {() => (
        <StudentAttendanceContent
          key={urlToken ?? "sem-token"}
          urlToken={urlToken}
        />
      )}
    </PortalSectionFrame>
  );
}
