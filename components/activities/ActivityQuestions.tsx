"use client";

import { useState, type ReactNode } from "react";
import QuestionForm from "@/components/activities/QuestionForm";
import MathText from "@/components/MathText";
import {
  addQuestion,
  deleteQuestion,
  reorderQuestions,
  updateQuestion,
  type QuestionInput,
  type StaffActivity,
  type StaffQuestion,
} from "@/lib/activities";
import {
  optionLetter,
  pointsText,
  QUESTION_KIND_LABELS,
} from "@/lib/activity-text";
import { errorText } from "@/lib/api";
import { countText, numberText } from "@/lib/text";

/** Questões da atividade, com o gabarito, para escrever e corrigir. */
export default function ActivityQuestions({
  activity,
  onActivity,
}: {
  activity: StaffActivity;
  onActivity: (activity: StaffActivity) => void;
}) {
  const { questions, has_attempts: locked } = activity;
  // Questão aberta para edição, "nova", ou nenhuma. Uma atividade vazia já abre a primeira.
  const [editing, setEditing] = useState<string | null>(
    questions.length === 0 ? "nova" : null,
  );
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function run(action: () => Promise<StaffActivity>) {
    setBusy(true);
    setErrorMessage(null);
    try {
      onActivity(await action());
    } catch (error) {
      setErrorMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  function handleMove(index: number, step: 1 | -1) {
    const ids = questions.map(({ id }) => id);
    [ids[index], ids[index + step]] = [ids[index + step], ids[index]];
    run(() => reorderQuestions(activity.id, ids));
  }

  function handleDelete(question: StaffQuestion, number: number) {
    if (window.confirm(`Apagar a questão ${number}?`)) {
      run(() => deleteQuestion(question.id));
    }
  }

  async function handleAdd(input: QuestionInput, another: boolean) {
    onActivity(await addQuestion(activity.id, input));
    setEditing(another ? "nova" : null);
  }

  async function handleEdit(question: StaffQuestion, input: QuestionInput) {
    onActivity(await updateQuestion(question.id, input));
    setEditing(null);
  }

  const total = questions.reduce((sum, { points }) => sum + points, 0);

  return (
    <section aria-label="Questões" className="space-y-4">
      {questions.length > 0 && (
        <p className="text-base text-text">
          {countText(questions.length, "questão", "questões")},{" "}
          {pointsText(total)} no total.
          {activity.grading !== "sem_nota" &&
            ` Quem faz todos fica com ${numberText(activity.max_score)}.`}
        </p>
      )}
      {locked && (
        <p className="aviso aviso-atencao max-w-4xl">
          A turma já começou a responder, e por isso as questões não entram, não
          saem nem mudam de ordem. Se uma tem erro, corrija o texto, o gabarito
          ou os pontos, ou anule a questão: o site refaz as notas que lançou.
        </p>
      )}
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro">
          {errorMessage}
        </p>
      )}

      <ol className="space-y-4">
        {questions.map((question, index) => (
          <li key={question.id}>
            {editing === question.id ? (
              <QuestionForm
                question={question}
                number={index + 1}
                locked={locked}
                onSave={(input) => handleEdit(question, input)}
                onCancel={() => setEditing(null)}
              />
            ) : (
              <QuestionCard question={question} number={index + 1}>
                <button
                  type="button"
                  onClick={() => setEditing(question.id)}
                  className="botao-mini botao-contorno"
                >
                  Editar
                  <span className="sr-only"> a questão {index + 1}</span>
                </button>
                {!locked && (
                  <>
                    {index > 0 && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleMove(index, -1)}
                        className="link-texto text-[0.9375rem]"
                      >
                        Subir
                        <span className="sr-only"> a questão {index + 1}</span>
                      </button>
                    )}
                    {index < questions.length - 1 && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleMove(index, 1)}
                        className="link-texto text-[0.9375rem]"
                      >
                        Descer
                        <span className="sr-only"> a questão {index + 1}</span>
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleDelete(question, index + 1)}
                      className="link-texto text-[0.9375rem]"
                    >
                      Apagar
                      <span className="sr-only"> a questão {index + 1}</span>
                    </button>
                  </>
                )}
              </QuestionCard>
            )}
          </li>
        ))}
      </ol>

      {!locked &&
        (editing === "nova" ? (
          <QuestionForm
            // Depois de salvar uma, o formulário da próxima vem vazio, com o mesmo tipo.
            key={questions.length}
            defaultKind={questions.at(-1)?.kind}
            number={questions.length + 1}
            locked={false}
            autoFocus={questions.length > 0}
            onSave={handleAdd}
            onCancel={questions.length > 0 ? () => setEditing(null) : undefined}
          />
        ) : (
          <button
            type="button"
            onClick={() => setEditing("nova")}
            className="botao botao-pequeno botao-contorno"
          >
            Acrescentar questão
          </button>
        ))}
    </section>
  );
}

function QuestionCard({
  question,
  number,
  children,
}: {
  question: StaffQuestion;
  number: number;
  children: ReactNode;
}) {
  return (
    <article className="cartao-item p-4 sm:p-5">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <h2 className="font-display text-lg font-semibold text-text">
          Questão {number}
        </h2>
        <p className="text-[0.9375rem] text-secondary">
          {QUESTION_KIND_LABELS[question.kind]}, {pointsText(question.points)}
        </p>
        {question.is_annulled && (
          <span className="etiqueta border-dados/50 bg-dados/20 text-text">
            Anulada: todos ganham os pontos
          </span>
        )}
      </header>
      <p className="mt-2 max-w-3xl whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
        <MathText>{question.statement}</MathText>
      </p>
      {question.options.length > 0 && (
        <ol className="mt-3 max-w-3xl space-y-1.5">
          {question.options.map((option, index) => {
            const letter = optionLetter(index);
            const isRight = letter === question.correct_answer;
            return (
              <li
                key={letter}
                className="flex flex-wrap items-baseline gap-x-2 text-base text-text"
              >
                <span className="font-medium">{letter})</span>
                <span className="min-w-0 [overflow-wrap:anywhere]">
                  <MathText>{option}</MathText>
                </span>
                {isRight && (
                  <span className="etiqueta border-computacao/40 bg-computacao/15 text-secondary">
                    Certa
                  </span>
                )}
              </li>
            );
          })}
        </ol>
      )}
      {question.kind === "numerica" && (
        <p className="mt-3 text-base text-text">
          Resposta certa: <strong>{question.correct_answer}</strong>
          {question.tolerance > 0 &&
            `, com diferença de até ${String(question.tolerance).replace(".", ",")}`}
        </p>
      )}
      {question.explanation && (
        <div className="mt-3 max-w-3xl border-l-2 border-secondary/30 pl-4">
          <p className="text-sm font-medium text-secondary">Resolução</p>
          <p className="mt-1 whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
            <MathText>{question.explanation}</MathText>
          </p>
        </div>
      )}
      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3">
        {children}
      </div>
    </article>
  );
}
