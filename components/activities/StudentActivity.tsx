"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import type { ActivityHeading } from "@/components/activities/ActivityWorkspace";
import AnswerSheet from "@/components/activities/AnswerSheet";
import CorrectedQuestion from "@/components/activities/CorrectedQuestion";
import MathText from "@/components/MathText";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  getMyActivity,
  startActivity,
  type StudentActivityState,
} from "@/lib/activities";
import { gradeFromPoints, pointsText, studentRules } from "@/lib/activity-text";
import { errorText } from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";
import { numberText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

/** Uma atividade para o aluno: as regras, as questões e, depois da entrega, a correção. */
export default function StudentActivity({
  activityId,
  onHeading,
}: {
  activityId: string;
  onHeading: (heading: ActivityHeading) => void;
}) {
  const load = useCallback(async () => {
    const state = await getMyActivity(activityId);
    onHeading(state.activity);
    return state;
  }, [activityId, onHeading]);
  const { data: state, setData, errorMessage, reload } = useLoaded(load);

  const resultRef = useRef<HTMLElement>(null);
  // O que acabou de acontecer com a entrega; leva a pessoa ao resultado.
  const [notice, setNotice] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  useEffect(() => {
    if (notice) resultRef.current?.focus();
  }, [notice, state]);

  const handleClosed = useCallback(
    (message: string) => {
      reload().then(() => setNotice(message));
    },
    [reload],
  );

  if (!state) return <ParteCarregando erro={errorMessage} aoTentar={reload} />;

  async function handleStart() {
    setStarting(true);
    setStartError(null);
    try {
      setData(await startActivity(activityId));
      setNotice(null);
    } catch (error) {
      setStartError(errorText(error));
      // Se a situação mudou (o prazo acabou, por exemplo), mostra como está.
      reload();
    } finally {
      setStarting(false);
    }
  }

  const { activity, attempt } = state;
  if (activity.in_progress && attempt) {
    return (
      <AnswerSheet
        state={state}
        attempt={attempt}
        onDelivered={(delivered) => {
          setData(delivered);
          setNotice("Entregue.");
        }}
        onClosed={handleClosed}
      />
    );
  }

  return (
    <div className="max-w-4xl space-y-6">
      <section
        ref={resultRef}
        tabIndex={-1}
        aria-label={attempt ? "Sua entrega" : "Antes de começar"}
        className="cartao p-5 sm:p-6"
      >
        {notice && (
          <p role="status" className="aviso aviso-ok mb-4">
            {notice}
          </p>
        )}
        {attempt ? (
          <Result state={state} />
        ) : (
          <>
            <h2 className="font-display text-xl font-semibold text-text">
              {activity.phase === "aberta"
                ? "Antes de começar"
                : activity.phase === "em_breve"
                  ? `Abre em ${activity.opens_at ? dateTimeText(activity.opens_at) : ""}`
                  : "O prazo acabou, e você não entregou"}
            </h2>
            {activity.phase === "encerrada" ? (
              <p className="mt-2 text-base text-text">
                Era para entregar até{" "}
                {activity.due_at && dateTimeText(activity.due_at)}. Se houve um
                imprevisto, fale com o professor.
              </p>
            ) : (
              <ul className="mt-3 space-y-1.5 text-base leading-relaxed text-text">
                {studentRules(state).map((rule) => (
                  <li key={rule}>{rule}</li>
                ))}
              </ul>
            )}
          </>
        )}

        {state.instructions && !attempt && activity.phase !== "encerrada" && (
          <div className="mt-5 border-l-2 border-secondary/30 pl-4">
            <h3 className="text-sm font-medium text-secondary">
              Instruções do professor
            </h3>
            <p className="mt-1 whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
              <MathText>{state.instructions}</MathText>
            </p>
          </div>
        )}

        {startError && (
          <p role="alert" className="aviso aviso-erro mt-5">
            {startError}
          </p>
        )}
        {state.can_start && (
          <button
            type="button"
            disabled={starting}
            onClick={handleStart}
            className={`botao mt-6 ${attempt ? "botao-pequeno botao-contorno" : "botao-principal"}`}
          >
            {starting ? "Abrindo..." : attempt ? "Tentar de novo" : "Começar"}
          </button>
        )}
      </section>

      {attempt && (
        <ol className="space-y-4">
          {state.questions.map((question, index) => (
            <li key={question.id}>
              <CorrectedQuestion question={question} number={index + 1} />
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

/** Como foi a última entrega, até onde o aluno já pode saber. */
function Result({ state }: { state: StudentActivityState }) {
  const { activity, attempt, feedback, feedback_visible } = state;
  if (!attempt) return null;
  const { total_points, max_score, best_points } = activity;
  const { points } = attempt;

  let sentence: string;
  if (!feedback_visible) {
    sentence =
      feedback === "apos_prazo" && activity.due_at
        ? `A correção aparece depois do prazo, em ${dateTimeText(activity.due_at)}.`
        : "A correção aparece quando a equipe liberar.";
  } else if (points === null) {
    sentence = "Falta a equipe corrigir as questões abertas.";
  } else {
    sentence =
      max_score === null
        ? "Esta atividade não vale nota."
        : `Isso dá ${numberText(gradeFromPoints(points, total_points, max_score))} de ${numberText(max_score)}.`;
  }

  return (
    <>
      <h2 className="font-display text-2xl font-semibold text-text">
        {feedback_visible && points !== null
          ? `Você fez ${numberText(points)} de ${pointsText(total_points)}`
          : "Entrega recebida"}
      </h2>
      <p className="mt-2 text-base leading-relaxed text-text">
        {sentence}{" "}
        {attempt.submitted_at &&
          `Entregue em ${dateTimeText(attempt.submitted_at)}${
            activity.max_attempts > 1 ? `, na ${attempt.number}ª tentativa` : ""
          }.`}
      </p>
      {feedback_visible &&
        points !== null &&
        best_points !== null &&
        best_points > points && (
          <p className="text-base text-text">
            Vale a sua melhor tentativa, que fez {pointsText(best_points)}.
          </p>
        )}
      {state.can_start && (
        <p className="text-base text-text">
          Você ainda pode tentar de novo. As respostas certas aparecem quando
          não houver mais tentativa.
        </p>
      )}
      {max_score !== null && feedback_visible && points !== null && (
        <p className="mt-2 text-base text-text">
          A nota que vale é a que está em{" "}
          <Link href="/painel/notas" className="link-texto">
            Notas
          </Link>
          .
        </p>
      )}
    </>
  );
}
