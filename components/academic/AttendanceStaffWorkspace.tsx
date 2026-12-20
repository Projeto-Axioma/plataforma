"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import { ATTENDANCE_STATUS_META } from "@/lib/academic-labels";
import {
  ApiError,
  closeClassSession,
  closeSessionQr,
  createClassSession,
  createTeamTask,
  getSessionAttendance,
  listAcademicCourses,
  listCourseSessions,
  openSessionQr,
  updateSessionAttendance,
  type AcademicCourseSummary,
  type AttendanceStatus,
  type ClassSessionPublic,
  type CourseRosterStudent,
  type QRSessionResponse,
  type SessionAttendanceResponse,
} from "@/lib/api";

const STATUS_CHOICES: AttendanceStatus[] = ["presente", "justificada", "falta"];

// A API limita cada código a 5 minutos; a tela pede um código novo a cada 30 s.
const QR_TTL_MINUTES = 5;
const QR_RENEW_INTERVAL_MS = 30_000;
const QR_CLOCK_TICK_MS = 5_000;

// O vencimento do código é contado a partir do tempo restante informado pela API e
// medido com performance.now(), que não depende do relógio do computador da sala
// (adiantado ou atrasado, ele esconderia um QR recém-gerado).
type ShownQr = QRSessionResponse & { deadlineMs: number };

function withDeadline(res: QRSessionResponse): ShownQr {
  return {
    ...res,
    deadlineMs: performance.now() + res.remaining_seconds * 1000,
  };
}

// Respostas que encerram a renovação automática (a tela volta a esperar um clique).
function renewStopMessage(error: ApiError): string | null {
  switch (error.status) {
    case 400:
      // A chamada foi encerrada (talvez em outro aparelho).
      return error.message;
    case 401:
      return "Sua sessão expirou. Entre de novo para continuar a chamada por QR Code.";
    case 403:
      return "Você não tem permissão para renovar o QR Code desta aula.";
    case 409:
      return "O QR Code desta aula foi desativado. Clique em Gerar QR Code para abrir de novo.";
    default:
      return null;
  }
}

function AttendanceStaffContent() {
  const [courses, setCourses] = useState<AcademicCourseSummary[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [sessions, setSessions] = useState<ClassSessionPublic[]>([]);
  const [selectedSessionId, setSelectedSessionId] = useState("");
  const [attendance, setAttendance] =
    useState<SessionAttendanceResponse | null>(null);
  const [qrInfo, setQrInfo] = useState<ShownQr | null>(null);
  const [dropoutAlerts, setDropoutAlerts] = useState<CourseRosterStudent[]>([]);

  const [newDate, setNewDate] = useState("2027-03-20");
  const [newTopic, setNewTopic] = useState("");
  const [creating, setCreating] = useState(false);
  const [closing, setClosing] = useState(false);
  const [qrBusy, setQrBusy] = useState(false);
  const [qrRenewFailed, setQrRenewFailed] = useState(false);
  const [nowMs, setNowMs] = useState(() => performance.now());
  const [creatingAlertFor, setCreatingAlertFor] = useState<string | null>(null);
  const [createdAlertTasks, setCreatedAlertTasks] = useState<
    Record<string, true>
  >({});
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadAttendance = useCallback(async (sessionId: string) => {
    try {
      const data = await getSessionAttendance(sessionId);
      setAttendance(data);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao carregar lista da chamada.",
      );
    }
  }, []);

  const loadSessions = useCallback(
    async (courseId: string, preferredSessionId?: string) => {
      try {
        const list = await listCourseSessions(courseId);
        setSessions(list);
        const target =
          list.find((s) => s.id === preferredSessionId) ??
          list.find((s) => s.status === "aberta") ??
          list[0] ??
          null;
        if (target) {
          setSelectedSessionId(target.id);
          await loadAttendance(target.id);
        } else {
          setSelectedSessionId("");
          setAttendance(null);
        }
      } catch (error) {
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Erro ao listar encontros da turma.",
        );
      }
    },
    [loadAttendance],
  );

  // Renovação automática do QR enquanto ele está na tela. Se a rede cair, o código
  // exibido continua valendo até expirar (a API aceita códigos de até 5 minutos) e a
  // tela tenta de novo no próximo ciclo.
  const qrSessionId = qrInfo?.session_id ?? null;
  useEffect(() => {
    if (!qrSessionId) return;
    let cancelled = false;
    let inFlight = false;

    async function renew(sessionId: string) {
      if (inFlight) return;
      inFlight = true;
      try {
        const res = await openSessionQr(sessionId, QR_TTL_MINUTES, true);
        if (cancelled) return;
        setQrInfo(withDeadline(res));
        setQrRenewFailed(false);
      } catch (error) {
        if (cancelled) return;
        const stopMessage =
          error instanceof ApiError ? renewStopMessage(error) : null;
        if (stopMessage) {
          // Chamada encerrada, QR desativado (talvez em outro aparelho) ou sessão
          // sem permissão: para de renovar e avisa. Queda de rede e erro do servidor
          // não entram aqui: a tela tenta de novo no próximo ciclo.
          setQrInfo(null);
          setQrRenewFailed(false);
          setErrorMessage(stopMessage);
          if (error instanceof ApiError && error.status === 409) {
            void loadAttendance(sessionId);
          }
        } else {
          setQrRenewFailed(true);
        }
      } finally {
        inFlight = false;
        if (!cancelled) setNowMs(performance.now());
      }
    }

    const renewTimer = window.setInterval(
      () => renew(qrSessionId),
      QR_RENEW_INTERVAL_MS,
    );
    const clockTimer = window.setInterval(
      () => setNowMs(performance.now()),
      QR_CLOCK_TICK_MS,
    );
    return () => {
      cancelled = true;
      window.clearInterval(renewTimer);
      window.clearInterval(clockTimer);
    };
  }, [qrSessionId, loadAttendance]);

  useEffect(() => {
    let active = true;

    async function init() {
      try {
        const list = await listAcademicCourses();
        if (!active) return;
        setCourses(list);
        const initial =
          list.find((c) => c.enrolled_count > 0) ?? list[0] ?? null;
        if (initial) {
          setSelectedCourseId(initial.id);
          await loadSessions(initial.id);
        }
      } catch (error) {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar as turmas.",
        );
      }
    }

    init();
    return () => {
      active = false;
    };
  }, [loadSessions]);

  async function handleCourseChange(courseId: string) {
    setSelectedCourseId(courseId);
    setQrInfo(null);
    setDropoutAlerts([]);
    setFeedback(null);
    setErrorMessage(null);
    await loadSessions(courseId);
  }

  async function handleSessionChange(sessionId: string) {
    setSelectedSessionId(sessionId);
    setQrInfo(null);
    setDropoutAlerts([]);
    setFeedback(null);
    setErrorMessage(null);
    await loadAttendance(sessionId);
  }

  async function handleCreateSession(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedCourseId) return;
    setFeedback(null);
    setErrorMessage(null);
    setCreating(true);
    try {
      const created = await createClassSession(selectedCourseId, {
        session_date: newDate,
        topic: newTopic,
      });
      setNewTopic("");
      setQrInfo(null);
      setFeedback("Nova aula criada e pronta para chamada.");
      await loadSessions(selectedCourseId, created.id);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError ? error.message : "Erro ao criar encontro.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function handleMarkStudent(
    studentUserId: string,
    status: AttendanceStatus,
  ) {
    if (!selectedSessionId) return;
    setErrorMessage(null);
    try {
      const updated = await updateSessionAttendance(selectedSessionId, [
        { student_user_id: studentUserId, status },
      ]);
      setAttendance(updated);
      setFeedback("Presença registrada.");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível salvar a marcação.",
      );
    }
  }

  async function handleMarkAllPresent() {
    if (!selectedSessionId || !attendance || attendance.rows.length === 0) {
      return;
    }
    setErrorMessage(null);
    try {
      const updated = await updateSessionAttendance(
        selectedSessionId,
        attendance.rows.map((row) => ({
          student_user_id: row.student_user_id,
          status: "presente",
        })),
      );
      setAttendance(updated);
      setFeedback("Todos os alunos da turma foram marcados como presentes.");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro na marcação em lote.",
      );
    }
  }

  async function handleOpenQr() {
    if (!selectedSessionId) return;
    setErrorMessage(null);
    setQrBusy(true);
    try {
      const res = await openSessionQr(selectedSessionId, QR_TTL_MINUTES);
      setQrInfo(withDeadline(res));
      setQrRenewFailed(false);
      setNowMs(performance.now());
      await loadAttendance(selectedSessionId);
      setFeedback(
        "QR Code gerado. Ele é renovado sozinho a cada 30 segundos enquanto esta tela estiver aberta.",
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError ? error.message : "Erro ao abrir QR Code.",
      );
    } finally {
      setQrBusy(false);
    }
  }

  async function handleCloseQr() {
    if (!selectedSessionId) return;
    setErrorMessage(null);
    setQrBusy(true);
    // Tira o QR da tela antes de chamar a API: a renovação automática para na hora e
    // uma renovação em voo é descartada, em vez de reaparecer depois do fechamento.
    const shownQr = qrInfo;
    setQrInfo(null);
    try {
      await closeSessionQr(selectedSessionId);
      await loadAttendance(selectedSessionId);
      setFeedback("QR Code da aula desativado.");
    } catch (error) {
      // Não desativou: o QR segue ativo no servidor, então a tela volta a exibi-lo.
      setQrInfo(shownQr);
      setErrorMessage(
        error instanceof ApiError ? error.message : "Erro ao fechar QR Code.",
      );
    } finally {
      setQrBusy(false);
    }
  }

  async function handleCloseSession() {
    if (!selectedSessionId) return;
    setErrorMessage(null);
    setClosing(true);
    try {
      const res = await closeClassSession(selectedSessionId);
      setQrInfo(null);
      setDropoutAlerts(res.dropout_alerts);
      setFeedback(
        `Chamada encerrada (${res.absentees_marked} falta(s) automática(s) registrada(s)).`,
      );
      await loadSessions(selectedCourseId, selectedSessionId);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível encerrar a chamada.",
      );
    } finally {
      setClosing(false);
    }
  }

  async function handleCreateDropoutTask(alert: CourseRosterStudent) {
    setErrorMessage(null);
    setCreatingAlertFor(alert.student_user_id);
    const selectedCourse = courses.find(
      (item) => item.id === selectedCourseId,
    );
    try {
      await createTeamTask({
        title: `Contato de evasão: ${alert.full_name}`,
        category: "acompanhamento",
        priority: "alta",
        description: `Aluno(a) ${alert.full_name} (${alert.email}) atingiu 2 sábados seguidos de falta em ${selectedCourse?.name ?? "turma"}. Frequência atual: ${alert.frequency_pct.toFixed(1)}%.`,
      });
      setCreatedAlertTasks((prev) => ({
        ...prev,
        [alert.student_user_id]: true,
      }));
      setFeedback(`Tarefa de acompanhamento criada para ${alert.full_name}.`);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível criar a tarefa de contato.",
      );
    } finally {
      setCreatingAlertFor(null);
    }
  }

  const qrExpired = qrInfo !== null && qrInfo.deadlineMs <= nowMs;

  return (
    <div className="space-y-6">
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

      {dropoutAlerts.length > 0 && (
        <section
          role="status"
          className="rounded-tr-[2rem] border border-dados bg-dados/20 p-5 text-sm text-secondary"
        >
          <p className="font-display font-semibold">
            Alerta automático de evasão (2 sábados seguidos de falta)
          </p>
          <ul className="mt-2 space-y-2 text-sm">
            {dropoutAlerts.map((alert) => {
              const created = Boolean(createdAlertTasks[alert.student_user_id]);
              return (
                <li
                  key={alert.student_user_id}
                  className="flex flex-wrap items-center justify-between gap-2"
                >
                  <span>
                    <strong>{alert.full_name}</strong> ({alert.email}) —
                    frequência atual {alert.frequency_pct.toFixed(1)}%
                  </span>
                  {created ? (
                    <span className="inline-flex items-center gap-2 font-semibold text-secondary">
                      <span>Tarefa criada</span>
                      <Link
                        href="/painel/tarefas"
                        className="underline decoration-secondary/40 underline-offset-2 hover:text-text"
                      >
                        Abrir em Tarefas
                      </Link>
                    </span>
                  ) : (
                    <button
                      type="button"
                      disabled={creatingAlertFor !== null}
                      onClick={() => handleCreateDropoutTask(alert)}
                      className="font-display rounded-tr-[0.95rem] border border-secondary/35 bg-surface px-2.5 py-1 text-sm font-medium text-secondary transition-colors hover:border-secondary disabled:opacity-55"
                    >
                      {creatingAlertFor === alert.student_user_id
                        ? "Criando..."
                        : "Criar tarefa de contato"}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      <section className="grid grid-cols-1 gap-4 rounded-tr-[2rem] border border-secondary/15 bg-background p-6 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <label
            htmlFor="chamada-course"
            className="block text-sm font-semibold text-secondary/80"
          >
            Turma
          </label>
          <select
            id="chamada-course"
            value={selectedCourseId}
            onChange={(event) => handleCourseChange(event.target.value)}
            className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm font-semibold text-secondary focus:border-secondary"
          >
            {courses.map((course) => (
              <option key={course.id} value={course.id}>
                {course.name} ({course.enrolled_count} alunos)
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-4">
          <label
            htmlFor="chamada-session"
            className="block text-sm font-semibold text-secondary/80"
          >
            Encontro / Sábado
          </label>
          <select
            id="chamada-session"
            value={selectedSessionId}
            onChange={(event) => handleSessionChange(event.target.value)}
            className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm text-text focus:border-secondary"
          >
            {sessions.length === 0 ? (
              <option value="">Nenhum encontro criado</option>
            ) : (
              sessions.map((session) => (
                <option key={session.id} value={session.id}>
                  {session.session_date} · {session.topic} (
                  {session.status === "aberta" ? "Aberta" : "Encerrada"})
                </option>
              ))
            )}
          </select>
        </div>

        <form
          onSubmit={handleCreateSession}
          className="flex flex-wrap items-end gap-2 lg:col-span-4"
        >
          <div>
            <label
              htmlFor="new-session-date"
              className="block text-sm font-semibold text-secondary/80"
            >
              Nova data
            </label>
            <input
              id="new-session-date"
              type="date"
              required
              value={newDate}
              onChange={(event) => setNewDate(event.target.value)}
              className="mt-1.5 rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-2.5 py-2 text-sm text-text focus:border-secondary"
            />
          </div>
          <div className="min-w-[140px] flex-1">
            <label
              htmlFor="new-session-topic"
              className="block text-sm font-semibold text-secondary/80"
            >
              Tema da aula
            </label>
            <input
              id="new-session-topic"
              type="text"
              required
              minLength={2}
              value={newTopic}
              onChange={(event) => setNewTopic(event.target.value)}
              placeholder="Ex.: Encontro 3"
              className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm text-text focus:border-secondary"
            />
          </div>
          <button
            type="submit"
            disabled={creating}
            className="font-display rounded-tl-[0.95rem] bg-secondary px-3.5 py-2 text-sm font-medium text-white hover:bg-text disabled:opacity-55 transition-colors"
          >
            {creating ? "Criando..." : "+ Criar aula"}
          </button>
        </form>
      </section>

      {attendance && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-secondary/15 pb-4">
              <div>
                <h2 className="font-display text-xl font-semibold text-text">
                  {attendance.session.topic}
                </h2>
                <p className="mt-1 text-sm text-secondary">
                  Chamada rápida 1-toque · {attendance.session.session_date}
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={handleMarkAllPresent}
                  className="font-display rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-1.5 text-sm font-medium text-secondary hover:border-secondary transition-colors"
                >
                  Marcar todos presentes
                </button>
                {attendance.session.status === "aberta" && (
                  <button
                    type="button"
                    disabled={closing}
                    onClick={handleCloseSession}
                    className="font-display rounded-tl-[0.95rem] bg-secondary px-3.5 py-1.5 text-sm font-medium text-white hover:bg-text disabled:opacity-55 transition-colors"
                  >
                    {closing ? "Encerrando..." : "Encerrar chamada"}
                  </button>
                )}
              </div>
            </div>

            {attendance.rows.length === 0 ? (
              <p className="mt-4 text-sm text-text/75">
                Nenhum estudante matriculado nesta turma ainda.
              </p>
            ) : (
              <ul className="mt-4 divide-y divide-secondary/10">
                {attendance.rows.map((row) => (
                  <li
                    key={row.student_user_id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div>
                      <p className="text-sm font-semibold text-secondary">
                        {row.full_name}
                        {row.method === "qr" && (
                          <span className="ml-2 rounded-tl-[0.6rem] border border-primary/35 bg-primary/15 px-2 py-0.5 text-sm text-secondary">
                            via QR
                          </span>
                        )}
                      </p>
                      <p className="text-sm text-text/70">
                        Frequência: {row.frequency_pct.toFixed(1)}%
                        {row.dropout_alert ? " · Alerta 2 faltas" : ""}
                      </p>
                    </div>

                    <div className="flex gap-1.5">
                      {STATUS_CHOICES.map((choice) => {
                        const activeChoice = row.status === choice;
                        const meta = ATTENDANCE_STATUS_META[choice];
                        return (
                          <button
                            key={choice}
                            type="button"
                            onClick={() =>
                              handleMarkStudent(row.student_user_id, choice)
                            }
                            className={`font-display rounded-tr-[0.95rem] border px-3 py-1.5 text-sm font-medium transition-colors ${
                              activeChoice
                                ? meta.badgeClass
                                : "border-secondary/20 bg-surface text-secondary hover:border-secondary"
                            }`}
                          >
                            {meta.label}
                          </button>
                        );
                      })}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 lg:col-span-5">
            <h2 className="font-display text-xl font-semibold text-text">
              QR Code rotativo
            </h2>
            <p className="mt-1 text-sm text-secondary">
              Modo 2 · Check-in em sala
            </p>
            <p className="mt-1 text-sm leading-relaxed text-text/75">
              Projete este QR na sala. Alunos autenticados escaneiam o código ou
              digitam os 6 caracteres em <code>/painel/presenca</code>. O código
              muda a cada 30 segundos e cada um vale por até 5 minutos.
            </p>

            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                disabled={qrBusy || attendance.session.status !== "aberta"}
                onClick={handleOpenQr}
                className="font-display rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-medium text-white hover:bg-text disabled:opacity-50 transition-colors"
              >
                {qrBusy ? "Gerando..." : qrInfo ? "Renovar QR Code agora" : "Gerar QR Code"}
              </button>
              {attendance.session.qr_short_code && (
                <button
                  type="button"
                  disabled={qrBusy}
                  onClick={handleCloseQr}
                  className="font-display rounded-tr-[0.95rem] border border-fisica/35 bg-surface px-3 py-2 text-sm font-medium text-fisica hover:bg-fisica/10 transition-colors"
                >
                  Desativar QR
                </button>
              )}
            </div>

            {qrInfo && qrExpired ? (
              <div
                role="alert"
                className="mt-5 rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 p-4 text-sm font-medium text-fisica"
              >
                O código expirou e não foi possível renová-lo. Verifique a conexão:
                a tela tenta de novo a cada 30 segundos, ou clique em{" "}
                <strong>Renovar QR Code agora</strong>. Enquanto isso, marque a presença
                pela lista ao lado.
              </div>
            ) : qrInfo ? (
              <div className="mt-5 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-5 text-center">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={qrInfo.qr_svg_data_uri}
                  alt={`QR Code para chamada ${qrInfo.short_code}`}
                  className="mx-auto h-44 w-44 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-2"
                />
                <p className="mt-3 text-sm text-secondary/75">
                  Código curto alternativo
                </p>
                <p
                  data-testid="qr-short-code"
                  className="mt-1 font-mono text-3xl font-semibold tracking-[0.2em] text-secondary"
                >
                  {qrInfo.short_code}
                </p>
                <p className="mt-2 text-sm text-text/70">
                  Renovado a cada 30 segundos, este código vale até{" "}
                  {new Date(qrInfo.expires_at).toLocaleTimeString("pt-BR")}
                </p>
                {qrRenewFailed && (
                  <p
                    role="status"
                    className="mt-3 rounded-lg border border-dados bg-dados/20 px-3 py-2 text-[11px] font-medium text-secondary"
                  >
                    Sem conexão para renovar o código. O código exibido continua
                    valendo até o horário acima; a tela tenta de novo sozinha.
                  </p>
                )}
              </div>
            ) : attendance.session.qr_short_code ? (
              <div className="mt-5 rounded-tr-[1.25rem] border border-primary/35 bg-primary/10 p-4 text-sm text-secondary">
                <p>
                  Há um QR ativo com código curto{" "}
                  <strong className="font-mono">
                    {attendance.session.qr_short_code}
                  </strong>
                  . Clique em <strong>Gerar QR Code</strong> para projetar a
                  imagem atualizada.
                </p>
              </div>
            ) : (
              <p className="mt-5 rounded-tr-[1.25rem] border border-secondary/10 bg-surface p-4 text-sm text-text/70">
                {attendance.session.status === "aberta"
                  ? "Clique em Gerar QR Code acima quando a aula começar."
                  : "Esta aula já foi encerrada."}
              </p>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

export default function AttendanceStaffWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ADM", "MEMBRO"]}
      friso={0}
      title="Chamada Rápida e QR Rotativo"
      subtitle="Combine marcação 1-toque no celular e QR Code rotativo em sala, com alerta automático quando houver 2 sábados seguidos de ausência."
    >
      {() => <AttendanceStaffContent />}
    </PortalSectionFrame>
  );
}
