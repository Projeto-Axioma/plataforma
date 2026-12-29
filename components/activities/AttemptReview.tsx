"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";
import VerdictTag, { AnswerVerdict } from "@/components/activities/VerdictTag";
import MathText from "@/components/MathText";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  getAttempt,
  reviewAttempt,
  type AttemptReview as Review,
  type ReviewedAnswer,
  type StaffActivity,
  type StaffQuestion,
} from "@/lib/activities";
import { optionLetter, pointsText } from "@/lib/activity-text";
import { errorText } from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";
import { countText, numberText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

interface AttemptReviewProps {
  activity: StaffActivity;
  attemptId: string;
  listUrl: string;
  /** Outra entrega que espera correção, se houver. */
  nextUrl: string | null;
  onSaved: () => void;
}

/** Uma entrega: as respostas do aluno, os pontos das abertas e os comentários. */
export default function AttemptReview({
  activity,
  attemptId,
  listUrl,
  nextUrl,
  onSaved,
}: AttemptReviewProps) {
  const {
    data: review,
    setData: setReview,
    errorMessage,
    reload,
  } = useLoaded(useCallback(() => getAttempt(attemptId), [attemptId]));
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  if (!review) return <ParteCarregando erro={errorMessage} aoTentar={reload} />;

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>,
    current: Review,
  ) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setSaved(false);
    setSaveError(null);
    try {
      const updated = await reviewAttempt(
        attemptId,
        current.answers
          .filter(({ value }) => value !== null)
          .map(({ question_id, given_points }) => {
            // Sem o campo na tela (questão anulada, por exemplo), ficam os pontos já dados.
            const points = data.get(`pontos-${question_id}`) ?? given_points;
            return {
              question_id,
              points: points === null || points === "" ? null : Number(points),
              comment: String(data.get(`comentario-${question_id}`) ?? ""),
            };
          }),
      );
      setReview(updated);
      setSaved(true);
      onSaved();
    } catch (error) {
      setSaveError(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  const { attempt, answers } = review;
  const total = activity.questions.reduce((sum, { points }) => sum + points, 0);
  const missing = answers.filter(({ points }) => points === null).length;

  return (
    <form
      onSubmit={(event) => handleSubmit(event, review)}
      className="cartao p-5 sm:p-6"
    >
      <Link href={listUrl} scroll={false} className="link-texto text-base">
        Todas as entregas
      </Link>
      <h2 className="mt-4 font-display text-2xl font-semibold text-text">
        {review.student_name}
      </h2>
      <p className="mt-1 text-base text-text">
        {attempt.submitted_at &&
          `Entregue em ${dateTimeText(attempt.submitted_at)}. `}
        {missing > 0
          ? `Falta dar os pontos de ${countText(missing, "questão aberta", "questões abertas")}.`
          : `Fez ${numberText(attempt.points ?? 0)} de ${pointsText(total)}.`}
      </p>

      <ol className="mt-5 space-y-4">
        {activity.questions.map((question, index) => {
          const answer = answers.find(
            ({ question_id }) => question_id === question.id,
          );
          return (
            answer && (
              <li key={question.id} className="cartao-item p-4 sm:p-5">
                <ReviewedQuestion
                  question={question}
                  number={index + 1}
                  answer={answer}
                  needsPoints={
                    question.kind === "aberta" &&
                    !question.is_annulled &&
                    activity.grading !== "respondidas"
                  }
                />
              </li>
            )
          );
        })}
      </ol>

      {saveError && (
        <p role="alert" className="aviso aviso-erro mt-5">
          {saveError}
        </p>
      )}
      {saved && (
        <p role="status" className="aviso aviso-ok mt-5">
          Correção salva.
          {missing > 0
            ? " A nota sai quando todas as abertas tiverem pontos."
            : activity.grading !== "sem_nota" &&
              " A nota já está na planilha da turma."}
        </p>
      )}
      <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3">
        <button
          type="submit"
          disabled={busy}
          className="botao botao-pequeno botao-principal"
        >
          {busy ? "Salvando..." : "Salvar correção"}
        </button>
        {nextUrl && (
          <Link href={nextUrl} className="link-texto text-base">
            Ir para a próxima que espera correção
          </Link>
        )}
      </div>
    </form>
  );
}

function ReviewedQuestion({
  question,
  number,
  answer,
  needsPoints,
}: {
  question: StaffQuestion;
  number: number;
  answer: ReviewedAnswer;
  needsPoints: boolean;
}) {
  const { value } = answer;
  const option = question.options.find(
    (_, index) => optionLetter(index) === value,
  );
  const comment = (
    <input
      type="text"
      name={`comentario-${question.id}`}
      maxLength={1000}
      defaultValue={answer.comment}
      className="campo-compacto"
    />
  );
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <h3 className="font-display text-lg font-semibold text-text">
          Questão {number}
        </h3>
        <p className="text-[0.9375rem] text-secondary">
          {answer.points === null
            ? `Vale ${pointsText(question.points)}`
            : `${numberText(answer.points)} de ${pointsText(question.points)}`}
        </p>
        {question.is_annulled ? (
          <VerdictTag tone="neutral">
            Anulada: todos ganham os pontos
          </VerdictTag>
        ) : (
          <AnswerVerdict correct={answer.correct} />
        )}
      </div>
      <p className="mt-2 max-w-3xl whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
        <MathText>{question.statement}</MathText>
      </p>

      <div className="mt-4 max-w-3xl border-l-2 border-secondary/30 pl-4">
        <p className="text-sm font-medium text-secondary">
          {value === null ? "Ficou em branco" : "Resposta do aluno"}
        </p>
        {value !== null && (
          <p className="mt-1 whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
            {option ? (
              <>
                {value}) <MathText>{option}</MathText>
              </>
            ) : (
              <MathText>{value}</MathText>
            )}
          </p>
        )}
        {answer.correct === false && question.correct_answer && (
          <p className="mt-1 text-[0.9375rem] text-text">
            O gabarito é {question.correct_answer}.
          </p>
        )}
      </div>

      {value !== null &&
        (needsPoints ? (
          <div className="mt-4 grid max-w-3xl gap-4 sm:grid-cols-[1fr_3fr]">
            <label>
              <span className="rotulo-campo mb-1.5">
                Pontos, de 0 a {numberText(question.points)}
              </span>
              <input
                type="number"
                name={`pontos-${question.id}`}
                min={0}
                max={question.points}
                step="any"
                defaultValue={answer.given_points ?? ""}
                className="campo-compacto"
              />
            </label>
            <label>
              <span className="rotulo-campo mb-1.5">Comentário (opcional)</span>
              {comment}
            </label>
          </div>
        ) : (
          <details open={answer.comment !== ""} className="mt-4 max-w-3xl">
            <summary className="link-texto w-fit cursor-pointer text-[0.9375rem]">
              Comentar
            </summary>
            <label className="mt-2 block">
              <span className="sr-only">Comentário da questão {number}</span>
              {comment}
            </label>
          </details>
        ))}
    </>
  );
}
