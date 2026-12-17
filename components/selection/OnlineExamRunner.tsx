"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  getMyExamAttempt,
  saveExamAnswer,
  startOrResumeExam,
  submitExamAttempt,
  type EditionPublic,
  type ExamAttemptStateResponse,
} from "@/lib/api";
import { formatRemainingSeconds } from "@/lib/selection-labels";

interface OnlineExamRunnerProps {
  edition: EditionPublic;
  publishedQuestionsCount: number;
  totalExamPoints: number;
  onAttemptSubmitted?: () => void;
}

const OPTION_KEYS = ["A", "B", "C", "D", "E"] as const;

export default function OnlineExamRunner({
  edition,
  publishedQuestionsCount,
  totalExamPoints,
  onAttemptSubmitted,
}: OnlineExamRunnerProps) {
  const [state, setState] = useState<ExamAttemptStateResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [confirmSubmit, setConfirmSubmit] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [saveFeedback, setSaveFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const expiredRefreshSentRef = useRef(false);

  useEffect(() => {
    let active = true;

    getMyExamAttempt()
      .then((data) => {
        if (!active) return;
        setState(data);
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

  const attemptStatus = state?.attempt?.status;
  const attemptExpiresAt = state?.attempt?.expires_at;

  useEffect(() => {
    if (attemptStatus !== "em_andamento" || !attemptExpiresAt) return;

    const interval = window.setInterval(() => {
      const current = Date.now();
      setNowMs(current);
      if (
        current >= Date.parse(attemptExpiresAt) &&
        !expiredRefreshSentRef.current
      ) {
        expiredRefreshSentRef.current = true;
        getMyExamAttempt()
          .then((updated) => {
            setState(updated);
            onAttemptSubmitted?.();
          })
          .catch(() => undefined);
      }
    }, 1000);

    return () => {
      window.clearInterval(interval);
    };
  }, [attemptExpiresAt, attemptStatus, onAttemptSubmitted]);

  async function handleStartOrResume() {
    setErrorMessage(null);
    setStarting(true);
    try {
      const data = await startOrResumeExam();
      setState(data);
      setNowMs(Date.now());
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
      <section className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm">
        <p className="font-mono text-xs text-secondary/75">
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
    return (
      <section className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-8">
        <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
          Prova Objetiva On-line · {edition.exam_duration_minutes} minutos
        </p>
        <h2 className="mt-2 font-display text-2xl font-bold text-secondary">
          Realizar prova de seleção ({edition.code})
        </h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-text/80 sm:text-base">
          Ao iniciar, você terá{" "}
          <strong>{edition.exam_duration_minutes} minutos</strong> (3 horas)
          para responder {publishedQuestionsCount} questões objetivas (total de{" "}
          {totalExamPoints.toFixed(1)} pontos). Suas marcações são salvas
          automaticamente a cada clique para proteger contra quedas de conexão.
        </p>

        {errorMessage && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
          >
            {errorMessage}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center gap-4">
          <button
            type="button"
            disabled={starting || !edition.exam_open || publishedQuestionsCount === 0}
            onClick={handleStartOrResume}
            className="rounded-lg bg-secondary px-5 py-3 text-sm font-semibold text-white transition-colors hover:bg-primary disabled:cursor-not-allowed disabled:opacity-55"
          >
            {starting ? "Preparando caderno..." : "Iniciar prova on-line agora"}
          </button>
          {!edition.exam_open && (
            <span className="font-mono text-xs text-fisica">
              A janela da prova está fechada no momento.
            </span>
          )}
        </div>
      </section>
    );
  }

  if (attempt.status !== "em_andamento") {
    return (
      <section className="rounded-2xl border border-computacao/35 bg-surface p-6 shadow-sm sm:p-8">
        <p className="font-mono text-xs font-medium uppercase tracking-widest text-computacao">
          Prova finalizada e corrigida
        </p>
        <h2 className="mt-2 font-display text-2xl font-bold text-secondary">
          Desempenho registrado na Chamada {edition.code}
        </h2>
        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-secondary/15 bg-background p-4">
            <p className="font-mono text-xs uppercase text-secondary/75">
              Pontuação obtida
            </p>
            <p className="mt-1 font-display text-3xl font-bold text-secondary">
              {(attempt.score ?? 0).toFixed(1)}{" "}
              <span className="text-base font-normal text-secondary/70">
                / {(state?.max_score ?? 0).toFixed(1)}
              </span>
            </p>
          </div>
          <div className="rounded-xl border border-secondary/15 bg-background p-4">
            <p className="font-mono text-xs uppercase text-secondary/75">
              Questões respondidas
            </p>
            <p className="mt-1 font-display text-2xl font-bold text-secondary">
              {answersMap.size} de {state?.questions.length ?? 0}
            </p>
          </div>
          <div className="rounded-xl border border-secondary/15 bg-background p-4">
            <p className="font-mono text-xs uppercase text-secondary/75">
              Envio registrado em
            </p>
            <p className="mt-1 font-mono text-sm font-semibold text-secondary">
              {attempt.submitted_at
                ? new Date(attempt.submitted_at).toLocaleString("pt-BR")
                : "Automático"}
            </p>
          </div>
        </div>
        <p className="mt-4 text-sm text-text/80">
          Caso alguma questão seja anulada pela coordenação, sua pontuação é
          recalculada automaticamente. Acompanhe sua situação no cartão acima.
        </p>
      </section>
    );
  }

  const questions = state?.questions ?? [];
  const safeIndex = Math.min(currentIndex, Math.max(0, questions.length - 1));
  const currentQuestion = questions[safeIndex];
  const remainingSeconds = Math.max(
    0,
    Math.floor((Date.parse(attempt.expires_at) - nowMs) / 1000),
  );
  const answeredCount = answersMap.size;

  return (
    <section
      aria-label="Caderno da prova on-line"
      className="rounded-2xl border border-secondary/20 bg-surface p-6 shadow-sm sm:p-8"
    >
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-secondary/15 pb-5">
        <div>
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Prova em andamento · {answeredCount}/{questions.length} respondidas
          </p>
          <h2 className="mt-1 font-display text-xl font-bold text-secondary sm:text-2xl">
            Caderno de Questões Objetivas
          </h2>
        </div>

        <div className="flex items-center gap-3">
          {saveFeedback && (
            <span className="font-mono text-xs text-computacao">
              {saveFeedback}
            </span>
          )}
          <div className="rounded-xl bg-secondary px-4 py-2 text-white">
            <span className="block font-mono text-[10px] uppercase tracking-wider text-alternative">
              Tempo restante
            </span>
            <span
              data-testid="exam-timer"
              className="font-mono text-lg font-bold tracking-wider"
            >
              {formatRemainingSeconds(remainingSeconds)}
            </span>
          </div>
        </div>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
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
              className={`h-9 min-w-10 rounded-lg border px-2.5 font-mono text-xs font-semibold transition-colors ${
                isCurrent
                  ? "border-primary bg-primary text-white"
                  : isAnswered
                    ? "border-computacao bg-computacao/15 text-secondary"
                    : "border-secondary/20 bg-background text-secondary/80 hover:border-primary"
              }`}
            >
              Q{question.order_index}
            </button>
          );
        })}
      </div>

      {currentQuestion && (
        <div className="mt-6 rounded-2xl border border-secondary/15 bg-background p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-xs font-semibold uppercase tracking-wider text-primary">
              Questão {currentQuestion.order_index} ·{" "}
              {currentQuestion.points.toFixed(1)} pts
            </span>
            {currentQuestion.is_annulled && (
              <span className="rounded-full border border-dados/45 bg-dados/20 px-3 py-0.5 font-mono text-xs font-semibold text-secondary">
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
                  className={`flex w-full items-start gap-3 rounded-xl border p-3.5 text-left transition-colors ${
                    isSelected
                      ? "border-primary bg-primary/15 text-secondary"
                      : "border-secondary/15 bg-surface text-text hover:border-primary/60"
                  }`}
                >
                  <span
                    className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg font-mono text-xs font-bold ${
                      isSelected
                        ? "bg-primary text-white"
                        : "border border-secondary/20 bg-background text-secondary"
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
            className="rounded-lg border border-secondary/25 bg-background px-4 py-2 text-xs font-semibold text-secondary transition-colors hover:border-primary disabled:opacity-45"
          >
            ← Anterior
          </button>
          <button
            type="button"
            disabled={safeIndex >= questions.length - 1}
            onClick={() =>
              setCurrentIndex((idx) => Math.min(questions.length - 1, idx + 1))
            }
            className="rounded-lg border border-secondary/25 bg-background px-4 py-2 text-xs font-semibold text-secondary transition-colors hover:border-primary disabled:opacity-45"
          >
            Próxima →
          </button>
        </div>

        {!confirmSubmit ? (
          <button
            type="button"
            onClick={() => setConfirmSubmit(true)}
            className="rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary"
          >
            Finalizar e enviar prova
          </button>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-secondary">
              Confirmar entrega?
            </span>
            <button
              type="button"
              disabled={submitting}
              onClick={handleSubmitExam}
              className="rounded-lg bg-computacao px-4 py-2 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-60"
            >
              {submitting ? "Enviando..." : "Sim, entregar prova"}
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => setConfirmSubmit(false)}
              className="rounded-lg border border-secondary/25 bg-background px-3 py-2 text-xs font-semibold text-secondary"
            >
              Cancelar
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
