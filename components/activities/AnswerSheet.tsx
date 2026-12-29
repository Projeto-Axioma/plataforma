"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import QuestionAnswer from "@/components/activities/QuestionAnswer";
import { useAnswers } from "@/components/activities/useAnswers";
import { useCountdown } from "@/components/activities/useCountdown";
import MathText from "@/components/MathText";
import {
  submitActivity,
  type StudentActivityState,
  type StudentAttempt,
} from "@/lib/activities";
import { LOGIN_EXPIRED } from "@/lib/answer-saver";
import { errorText } from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";
import { formatRemainingSeconds } from "@/lib/selection-labels";
import { listText } from "@/lib/text";

interface AnswerSheetProps {
  state: StudentActivityState;
  attempt: StudentAttempt;
  onDelivered: (state: StudentActivityState) => void;
  /** A tentativa acabou sem a pessoa entregar: o tempo ou o prazo terminou. */
  onClosed: (message: string) => void;
}

/** Folha de respostas de uma tentativa em andamento. */
export default function AnswerSheet({
  state,
  attempt,
  onDelivered,
  onClosed,
}: AnswerSheetProps) {
  const { activity, questions } = state;
  const { values, pending, change, leaveField, flush } = useAnswers(
    activity.id,
    questions,
    onClosed,
  );
  const handleTimeUp = useCallback(() => {
    flush().then(() =>
      onClosed("O tempo acabou. As respostas salvas foram entregues."),
    );
  }, [flush, onClosed]);
  const secondsLeft = useCountdown(attempt, handleTimeUp);
  // O servidor não aceita nada depois do fim: nos últimos segundos, salva a cada um.
  useEffect(() => {
    if (secondsLeft !== null && secondsLeft <= 3) flush();
  }, [secondsLeft, flush]);

  const confirmRef = useRef<HTMLDivElement>(null);
  const [confirming, setConfirming] = useState(false);
  const [delivering, setDelivering] = useState(false);
  const [deliveryError, setDeliveryError] = useState<string | null>(null);

  useEffect(() => {
    if (confirming) confirmRef.current?.focus();
  }, [confirming]);

  const blanks = questions.flatMap(({ id }, index) =>
    values.get(id)?.trim() ? [] : [String(index + 1)],
  );
  const waiting = [...pending.values()];
  // Falta de conexão ou de login vale para todas: aparece uma vez só, no topo.
  const blocked = waiting.find(({ problem, refused }) => problem && !refused);

  /** Entregar com resposta por salvar a deixaria de fora: salva tudo, ou para e avisa. */
  async function saveAndThen(action: () => void | Promise<void>) {
    setDeliveryError(null);
    setDelivering(true);
    try {
      if (await flush()) await action();
      else {
        setDeliveryError(
          "Há resposta que o site não conseguiu salvar. Veja o aviso na questão ou no topo da página e tente de novo.",
        );
      }
    } catch (error) {
      setDeliveryError(errorText(error));
    } finally {
      setDelivering(false);
    }
  }

  function handleDeliver() {
    return saveAndThen(async () =>
      onDelivered(await submitActivity(activity.id)),
    );
  }

  return (
    <div className="folha-de-respostas max-w-4xl">
      <div className="sticky top-[4.25rem] z-10 -mx-4 border-b-2 border-secondary bg-surface px-4 py-2.5 sm:top-[4.75rem] sm:mx-0 sm:px-0">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 text-[0.9375rem]">
          <p className="font-medium text-text">
            Respondidas: {questions.length - blanks.length} de{" "}
            {questions.length}
          </p>
          <p className="text-secondary">
            {waiting.some(({ refused }) => refused) || blocked
              ? "Há resposta sem salvar"
              : waiting.length > 0
                ? "Salvando..."
                : "Tudo salvo"}
          </p>
          {secondsLeft !== null && (
            <p className="font-medium text-text">
              Faltam{" "}
              <span
                role="timer"
                className={`font-mono tabular-nums ${secondsLeft <= 300 ? "text-fisica" : ""}`}
              >
                {formatRemainingSeconds(secondsLeft)}
              </span>
            </p>
          )}
        </div>
        {blocked && (
          <p role="alert" className="aviso aviso-erro mt-2">
            {blocked.problem}{" "}
            {blocked.problem === LOGIN_EXPIRED && (
              <a href="/entrar" target="_blank" className="link-texto">
                Abrir o login em outra aba
              </a>
            )}
          </p>
        )}
        <p role="status" className="sr-only">
          {secondsLeft !== null &&
            secondsLeft <= 300 &&
            (secondsLeft <= 60
              ? "Falta menos de 1 minuto."
              : "Faltam menos de 5 minutos.")}
        </p>
      </div>

      {(state.instructions || (activity.due_at && secondsLeft === null)) && (
        <div className="mt-6 space-y-2 text-base leading-relaxed text-text">
          {state.instructions && (
            <p className="whitespace-pre-line [overflow-wrap:anywhere]">
              <MathText>{state.instructions}</MathText>
            </p>
          )}
          {activity.due_at && secondsLeft === null && (
            <p>
              Entregue até {dateTimeText(activity.due_at)}. Você pode sair e
              voltar depois: o que está salvo continua aqui.
            </p>
          )}
        </div>
      )}

      <ol className="mt-6 space-y-5">
        {questions.map((question, index) => {
          const answer = pending.get(question.id);
          return (
            <li key={question.id}>
              <QuestionAnswer
                question={question}
                number={index + 1}
                value={values.get(question.id) ?? ""}
                problem={answer?.refused ? answer.problem : null}
                onChange={(value) => change(question, value)}
                onLeave={() => leaveField(question)}
              />
            </li>
          );
        })}
      </ol>

      <section aria-label="Entregar" className="cartao mt-6 p-5 sm:p-6">
        <p className="text-base text-text">
          {blanks.length === 0
            ? "Você respondeu todas as questões."
            : blanks.length === 1
              ? `Falta responder a questão ${blanks[0]}.`
              : `Falta responder as questões ${listText(blanks)}.`}
        </p>
        {deliveryError && (
          <p role="alert" className="aviso aviso-erro mt-4">
            {deliveryError}
          </p>
        )}
        {confirming ? (
          <div ref={confirmRef} tabIndex={-1} className="mt-4">
            <p className="text-base font-medium text-text">
              {activity.attempts_used < activity.max_attempts
                ? "Entregar esta tentativa? Depois você ainda pode fazer outra."
                : "Entregar? Depois não dá mais para mudar as respostas."}
            </p>
            <div className="mt-4 flex flex-wrap gap-3">
              <button
                type="button"
                disabled={delivering}
                onClick={handleDeliver}
                className="botao botao-pequeno botao-principal"
              >
                {delivering ? "Entregando..." : "Entregar agora"}
              </button>
              <button
                type="button"
                disabled={delivering}
                onClick={() => setConfirming(false)}
                className="botao botao-pequeno botao-contorno"
              >
                Continuar respondendo
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            disabled={delivering}
            onClick={() => saveAndThen(() => setConfirming(true))}
            className="botao botao-pequeno botao-principal mt-4"
          >
            {delivering ? "Salvando..." : "Entregar"}
          </button>
        )}
      </section>
    </div>
  );
}
