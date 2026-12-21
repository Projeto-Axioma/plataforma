"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  getMyExamAttempt,
  saveExamAnswer,
  startOrResumeExam,
  submitExamAttempt,
  type ExamAttemptStateResponse,
  type SelectionEditionPublic,
} from "@/lib/api";
import { attemptIsFinished, visibleExamScore } from "@/lib/exam-result";
import { formatRemainingSeconds } from "@/lib/selection-labels";

interface OnlineExamRunnerProps {
  edition: SelectionEditionPublic;
  publishedQuestionsCount: number;
  totalExamPoints: number;
  onAttemptSubmitted?: () => void;
}

const OPTION_KEYS = ["A", "B", "C", "D", "E"] as const;

// Se a atualização no fim do tempo falhar (rede instável), tenta de novo depois disto.
const EXPIRED_REFRESH_RETRY_MS = 5000;

// Tempo restante vem da API (remaining_seconds) e é contado com
// performance.now(), que não acompanha mudanças no relógio do aparelho.
interface TimerBase {
  remainingSeconds: number;
  receivedAtMs: number;
}

function buildTimerBase(data: ExamAttemptStateResponse): TimerBase | null {
  if (data.attempt?.status !== "em_andamento") return null;
  return {
    remainingSeconds: data.remaining_seconds,
    receivedAtMs: performance.now(),
  };
}

function formatDuracaoProva(minutos: number): string {
  const horas = Math.floor(minutos / 60);
  const resto = minutos % 60;
  if (horas === 0) return `${minutos} minutos`;
  const textoHoras = horas === 1 ? "1 hora" : `${horas} horas`;
  if (resto === 0) return textoHoras;
  return `${textoHoras} e ${resto} ${resto === 1 ? "minuto" : "minutos"}`;
}

export default function OnlineExamRunner({
  edition,
  publishedQuestionsCount,
  totalExamPoints,
  onAttemptSubmitted,
}: OnlineExamRunnerProps) {
  const [state, setState] = useState<ExamAttemptStateResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    if (!edition.exam_starts_at && !edition.exam_ends_at) return;
    const id = window.setInterval(() => setNowMs(Date.now()), 15_000);
    return () => window.clearInterval(id);
  }, [edition.exam_starts_at, edition.exam_ends_at]);
  const [honestyAccepted, setHonestyAccepted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [confirmSubmit, setConfirmSubmit] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [saveFeedback, setSaveFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [timerBase, setTimerBase] = useState<TimerBase | null>(null);
  const [clockMs, setClockMs] = useState(0);
  const expiredRefreshSentRef = useRef(false);

  useEffect(() => {
    let active = true;

    getMyExamAttempt()
      .then((data) => {
        if (!active) return;
        setState(data);
        setTimerBase(buildTimerBase(data));
        setLoading(false);
      })
      .catch((error) => {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar os dados da prova on-line.",
        );
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!timerBase) return;

    const interval = window.setInterval(() => {
      const now = performance.now();
      setClockMs(now);
      const elapsedSeconds = Math.max(0, now - timerBase.receivedAtMs) / 1000;
      if (
        timerBase.remainingSeconds - elapsedSeconds <= 0 &&
        !expiredRefreshSentRef.current
      ) {
        expiredRefreshSentRef.current = true;
        getMyExamAttempt()
          .then((updated) => {
            setState(updated);
            setTimerBase(buildTimerBase(updated));
            if (attemptIsFinished(updated)) {
              onAttemptSubmitted?.();
            } else {
              // O servidor ainda não encerrou (relógios um pouco diferentes): o novo
              // cronômetro pede outra atualização quando zerar.
              expiredRefreshSentRef.current = false;
            }
          })
          .catch(() => {
            window.setTimeout(() => {
              expiredRefreshSentRef.current = false;
            }, EXPIRED_REFRESH_RETRY_MS);
          });
      }
    }, 1000);

    return () => {
      window.clearInterval(interval);
    };
  }, [timerBase, onAttemptSubmitted]);

  async function handleStartOrResume() {
    setErrorMessage(null);
    setStarting(true);
    try {
      const data = await startOrResumeExam();
      setState(data);
      setTimerBase(buildTimerBase(data));
      expiredRefreshSentRef.current = false;
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível iniciar a prova on-line.",
      );
    } finally {
      setStarting(false);
    }
  }

  async function handleSelectOption(
    questionId: string,
    selectedOption: (typeof OPTION_KEYS)[number],
  ) {
    if (!state || state.attempt?.status !== "em_andamento") return;
    setErrorMessage(null);
    setSaveFeedback("Salvando resposta...");

    setState((prev) => {
      if (!prev) return prev;
      const existing = prev.answers.some((a) => a.question_id === questionId);
      const nextAnswers = existing
        ? prev.answers.map((a) =>
            a.question_id === questionId
              ? { ...a, selected_option: selectedOption }
              : a,
          )
        : [
            ...prev.answers,
            {
              question_id: questionId,
              selected_option: selectedOption,
              updated_at: new Date().toISOString(),
            },
          ];
      return { ...prev, answers: nextAnswers };
    });

    try {
      const saved = await saveExamAnswer(questionId, selectedOption);
      setState((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          answers: prev.answers.map((a) =>
            a.question_id === questionId ? saved : a,
          ),
        };
      });
      setSaveFeedback("Salvo automaticamente");
    } catch (error) {
      setSaveFeedback(null);
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao salvar sua resposta.",
      );
      getMyExamAttempt()
        .then((refreshed) => {
          setState(refreshed);
          setTimerBase(buildTimerBase(refreshed));
          if (refreshed.attempt?.status !== "em_andamento") {
            onAttemptSubmitted?.();
          }
        })
        .catch(() => undefined);
    }
  }

  async function handleSubmitExam() {
    setErrorMessage(null);
    setSubmitting(true);
    try {
      const finished = await submitExamAttempt();
      setState(finished);
      setTimerBase(buildTimerBase(finished));
      setConfirmSubmit(false);
      onAttemptSubmitted?.();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível finalizar a prova.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
        <p className="text-sm text-secondary">
          Carregando ambiente da prova on-line...
        </p>
      </section>
    );
  }

  const attempt = state?.attempt ?? null;
  const answersMap = new Map(
    (state?.answers ?? []).map((ans) => [ans.question_id, ans.selected_option]),
  );

  if (!attempt) {
    const duracaoProva = formatDuracaoProva(edition.exam_duration_minutes);
    return (
      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8">
        <h2 className="font-display text-2xl font-semibold text-text">
          Realizar prova de seleção ({edition.code})
        </h2>
        <p className="mt-1 text-sm font-medium text-secondary">
          Prova Objetiva On-line, {edition.exam_duration_minutes} minutos
        </p>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-text sm:text-base">
          Ao iniciar, você terá{" "}
          <strong>{edition.exam_duration_minutes} minutos</strong>
          {edition.exam_duration_minutes >= 60 && ` (${duracaoProva})`} para
          responder {publishedQuestionsCount} questões objetivas (total de{" "}
          {totalExamPoints.toFixed(1)} pontos). Suas marcações são salvas
          automaticamente a cada clique para proteger contra quedas de conexão.
        </p>

        <div
          role="note"
          aria-labelledby="aviso-honestidade-titulo"
          className="mt-6 max-w-2xl rounded-tr-[1.25rem] border border-dados/50 bg-dados/15 px-4 py-4 text-sm leading-relaxed text-text sm:text-base"
        >
          <h3
            id="aviso-honestidade-titulo"
            className="font-display text-lg font-semibold text-text"
          >
            Antes de começar: honestidade intelectual
          </h3>
          <p className="mt-2">
            O Regulamento do Projeto Axioma (seção 6, Código de ética e conduta)
            exige honestidade intelectual. Nesta prova é proibido usar
            inteligência artificial, consultar qualquer tipo de ajuda ou deixar
            outra pessoa fazer a prova por você.
          </p>
          <p className="mt-2 font-medium">
            Quem fizer isso é eliminado do processo seletivo.
          </p>
          <label className="mt-4 flex cursor-pointer items-start gap-3 font-medium">
            <input
              type="checkbox"
              checked={honestyAccepted}
              onChange={(event) => setHonestyAccepted(event.target.checked)}
              className="mt-1 size-5 shrink-0 accent-secondary"
            />
            <span>
              Li e entendi: vou fazer esta prova sozinho(a), sem usar
              inteligência artificial nem ajuda de ninguém.
            </span>
          </label>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="mt-4 rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
          >
            {errorMessage}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center gap-4">
          {(() => {
            const startsAtMs = edition.exam_starts_at
              ? Date.parse(edition.exam_starts_at)
              : null;
            const endsAtMs = edition.exam_ends_at
              ? Date.parse(edition.exam_ends_at)
              : null;
            const beforeWindow =
              startsAtMs !== null && Number.isFinite(startsAtMs) && nowMs < startsAtMs;
            const afterWindow =
              endsAtMs !== null && Number.isFinite(endsAtMs) && nowMs > endsAtMs;
            const windowBlocked = !edition.exam_open || beforeWindow || afterWindow;
            const windowMessage = !edition.exam_open
              ? "A janela da prova está fechada no momento."
              : beforeWindow
                ? "A janela da prova ainda não abriu."
                : afterWindow
                  ? "A janela da prova já foi encerrada."
                  : null;
            return (
              <>
                <button
                  type="button"
                  disabled={
                    starting ||
                    !honestyAccepted ||
                    windowBlocked ||
                    publishedQuestionsCount === 0
                  }
                  onClick={handleStartOrResume}
                  className="rounded-tl-[0.95rem] bg-secondary px-5 py-3 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-55"
                >
                  {starting ? "Preparando caderno..." : "Iniciar prova on-line agora"}
                </button>
                {windowMessage && (
                  <span className="text-sm text-fisica">{windowMessage}</span>
                )}
              </>
            );
          })()}
        </div>
      </section>
    );
  }

  if (attempt.status !== "em_andamento") {
    // Antes da publicação do resultado a API não manda a nota: nada de mostrar 0.0.
    const score = visibleExamScore(state);
    return (
      <section className="rounded-tr-[2rem] border border-computacao/35 bg-background p-6 sm:p-8">
        <h2 className="font-display text-2xl font-semibold text-text">
          {score === null
            ? `Respostas registradas na Chamada ${edition.code}`
            : `Desempenho registrado na Chamada ${edition.code}`}
        </h2>
        <p className="mt-1 text-sm font-medium text-secondary">
          {score === null ? "Prova enviada" : "Prova finalizada e corrigida"}
        </p>
        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
            {score === null ? (
              <>
                <p className="text-sm text-secondary">Prova enviada</p>
                <p className="mt-1 text-sm font-semibold text-secondary">
                  Nota divulgada com o resultado
                </p>
              </>
            ) : (
              <>
                <p className="text-sm text-secondary">Pontuação obtida</p>
                <p className="mt-1 font-display text-3xl font-semibold text-text">
                  {score.toFixed(1)}{" "}
                  <span className="text-base font-normal text-secondary">
                    / {(state?.max_score ?? 0).toFixed(1)}
                  </span>
                </p>
              </>
            )}
          </div>
          <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
            <p className="text-sm text-secondary">
              Questões respondidas
            </p>
            <p className="mt-1 font-display text-2xl font-semibold text-text">
              {answersMap.size} de {state?.questions.length ?? 0}
            </p>
          </div>
          <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
            <p className="text-sm text-secondary">
              Envio registrado em
            </p>
            <p className="mt-1 text-sm font-semibold text-secondary">
              {attempt.submitted_at
                ? new Date(attempt.submitted_at).toLocaleString("pt-BR")
                : "Automático"}
            </p>
          </div>
        </div>
        <p className="mt-4 text-sm text-text">
          {score === null
            ? "Sua nota e sua classificação aparecem aqui quando a coordenação publicar o resultado da seleção."
            : "Caso alguma questão seja anulada pela coordenação, sua pontuação é recalculada automaticamente. Acompanhe sua situação no cartão acima."}
        </p>
      </section>
    );
  }

  const questions = state?.questions ?? [];
  const safeIndex = Math.min(currentIndex, Math.max(0, questions.length - 1));
  const currentQuestion = questions[safeIndex];
  const remainingSeconds = timerBase
    ? Math.max(
        0,
        Math.floor(
          timerBase.remainingSeconds -
            Math.max(0, clockMs - timerBase.receivedAtMs) / 1000,
        ),
      )
    : 0;
  const answeredCount = answersMap.size;

  return (
    <section
      aria-label="Caderno da prova on-line"
      className="rounded-tr-[2rem] border border-secondary/20 bg-background p-6 sm:p-8"
    >
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-secondary/15 pb-5">
        <div>
          <h2 className="font-display text-xl font-semibold text-text sm:text-2xl">
            Caderno de Questões Objetivas
          </h2>
          <p className="mt-1 text-sm font-medium text-secondary">
            Prova em andamento, {answeredCount}/{questions.length} respondidas
          </p>
        </div>

        <div className="flex items-center gap-3">
          {saveFeedback && (
            <span className="text-sm text-computacao">
              {saveFeedback}
            </span>
          )}
          <div className="rounded-tl-[1.25rem] bg-secondary px-4 py-2 text-white">
            <span className="block text-sm text-alternative">
              Tempo restante
            </span>
            <span
              data-testid="exam-timer"
              className="text-lg font-semibold"
            >
              {formatRemainingSeconds(remainingSeconds)}
            </span>
          </div>
        </div>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="mt-4 rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      {/* Navegador de questões */}
      <div
        aria-label="Navegação entre questões"
        className="mt-5 flex flex-wrap gap-2"
      >
        {questions.map((question, idx) => {
          const isCurrent = idx === safeIndex;
          const isAnswered = answersMap.has(question.id);
          return (
            <button
              key={question.id}
              type="button"
              onClick={() => setCurrentIndex(idx)}
              className={`font-display h-9 min-w-10 rounded-tr-[0.95rem] border px-2.5 text-sm font-medium transition-colors ${
                isCurrent
                  ? "border-secondary bg-secondary text-white"
                  : isAnswered
                    ? "border-computacao bg-computacao/15 text-secondary"
                    : "border-secondary/20 bg-surface text-secondary hover:border-secondary"
              }`}
            >
              Q{question.order_index}
            </button>
          );
        })}
      </div>

      {currentQuestion && (
        <div className="mt-6 rounded-tr-[2rem] border border-secondary/15 bg-surface p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-semibold text-secondary">
              Questão {currentQuestion.order_index} ·{" "}
              {currentQuestion.points.toFixed(1)} pts
            </span>
            {currentQuestion.is_annulled && (
              <span className="rounded-tl-[0.6rem] border border-dados/45 bg-dados/20 px-3 py-0.5 text-sm font-medium text-secondary">
                Anulada (pontuação integral garantida)
              </span>
            )}
          </div>

          <p className="mt-3 whitespace-pre-line text-base leading-relaxed text-text">
            {currentQuestion.statement}
          </p>

          <div className="mt-5 space-y-2.5">
            {OPTION_KEYS.map((key) => {
              const optionText = currentQuestion.options_json[key];
              if (!optionText) return null;
              const isSelected = answersMap.get(currentQuestion.id) === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => handleSelectOption(currentQuestion.id, key)}
                  className={`font-display flex w-full items-start gap-3 rounded-tr-[1.25rem] border p-3.5 text-left transition-colors ${
                    isSelected
                      ? "border-primary bg-primary/15 text-secondary"
                      : "border-secondary/15 bg-background text-text hover:border-secondary"
                  }`}
                >
                  <span
                    className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-tr-[0.95rem] text-sm font-semibold ${
                      isSelected
                        ? "bg-secondary text-white"
                        : "border border-secondary/20 bg-surface text-secondary"
                    }`}
                  >
                    {key}
                  </span>
                  <span className="pt-0.5 text-sm leading-relaxed">
                    {optionText}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-secondary/15 pt-5">
        <div className="flex gap-2">
          <button
            type="button"
            disabled={safeIndex === 0}
            onClick={() => setCurrentIndex((idx) => Math.max(0, idx - 1))}
            className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-medium text-secondary transition-colors hover:border-secondary disabled:opacity-45"
          >
            Anterior
          </button>
          <button
            type="button"
            disabled={safeIndex >= questions.length - 1}
            onClick={() =>
              setCurrentIndex((idx) => Math.min(questions.length - 1, idx + 1))
            }
            className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-medium text-secondary transition-colors hover:border-secondary disabled:opacity-45"
          >
            Próxima
          </button>
        </div>

        {!confirmSubmit ? (
          <button
            type="button"
            onClick={() => setConfirmSubmit(true)}
            className="rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text"
          >
            Finalizar e enviar prova
          </button>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium text-secondary">
              Confirmar entrega?
            </span>
            <button
              type="button"
              disabled={submitting}
              onClick={handleSubmitExam}
              className="font-display rounded-tr-[0.95rem] bg-computacao px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:opacity-60"
            >
              {submitting ? "Enviando..." : "Sim, entregar prova"}
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => setConfirmSubmit(false)}
              className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-3 py-2 text-sm font-medium text-secondary transition-colors"
            >
              Cancelar
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
