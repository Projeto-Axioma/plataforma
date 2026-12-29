"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";
import AttemptReview from "@/components/activities/AttemptReview";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  getActivityResults,
  releaseFeedback,
  restoreGrade,
  type ActivityResults,
  type StaffActivity,
  type StudentResult,
} from "@/lib/activities";
import { errorText } from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";
import { countText, numberText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

/** Quem entregou, quanto fez e o que falta corrigir. `?entrega=` abre uma entrega. */
export default function ActivityResponses({
  activity,
  onActivity,
}: {
  activity: StaffActivity;
  onActivity: (activity: StaffActivity) => void;
}) {
  const attemptId = useSearchParams().get("entrega");
  const {
    data: results,
    errorMessage,
    reload,
  } = useLoaded(
    useCallback(() => getActivityResults(activity.id), [activity.id]),
  );
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  if (!activity.published) {
    return (
      <p className="cartao p-5 text-base text-text sm:p-6">
        As respostas aparecem aqui depois que você publicar a atividade.
      </p>
    );
  }
  if (!results)
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;

  const url = `/painel/atividades/${activity.id}?aba=respostas`;
  const waiting = results.students
    .flatMap(({ attempts }) => attempts)
    .filter(({ status }) => status === "enviada");

  if (attemptId) {
    const next = waiting.find(({ id }) => id !== attemptId);
    return (
      <AttemptReview
        key={attemptId}
        activity={activity}
        attemptId={attemptId}
        listUrl={url}
        nextUrl={next ? `${url}&entrega=${next.id}` : null}
        onSaved={reload}
      />
    );
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setActionError(null);
    try {
      await action();
    } catch (error) {
      setActionError(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  const graded = activity.grading !== "sem_nota";
  const delivered = results.students.filter(({ attempts }) =>
    attempts.some(({ status }) => status !== "em_andamento"),
  ).length;

  return (
    <div className="space-y-6">
      <section aria-labelledby="titulo-entregas" className="cartao p-5 sm:p-6">
        <h2
          id="titulo-entregas"
          className="font-display text-xl font-semibold text-text"
        >
          {delivered} de {countText(results.students.length, "aluno", "alunos")}{" "}
          {delivered === 1 ? "entregou" : "entregaram"}
        </h2>
        {waiting.length > 0 && (
          <p className="mt-1 text-base text-text">
            {countText(waiting.length, "entrega espera", "entregas esperam")} a
            sua correção nas questões abertas.
          </p>
        )}
        {activity.feedback === "quando_liberar" && (
          <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-base text-text">
            {activity.feedback_released
              ? "Os alunos já podem ver a correção."
              : "Os alunos ainda não veem a correção."}
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                run(async () =>
                  onActivity(
                    await releaseFeedback(
                      activity.id,
                      !activity.feedback_released,
                    ),
                  ),
                )
              }
              className={`botao-mini ${
                activity.feedback_released
                  ? "botao-contorno"
                  : "botao-principal"
              }`}
            >
              {activity.feedback_released
                ? "Esconder de novo"
                : "Liberar a correção"}
            </button>
          </p>
        )}
        {actionError && (
          <p role="alert" className="aviso aviso-erro mt-4">
            {actionError}
          </p>
        )}

        {results.students.length === 0 ? (
          <p className="mt-4 text-base text-text">
            Ainda não há aluno matriculado nesta turma.
          </p>
        ) : (
          <div
            className="mt-5 overflow-x-auto"
            tabIndex={0}
            role="region"
            aria-label="Entregas por aluno"
          >
            <table className="tabela-painel tabela-cartoes sm:min-w-[640px]">
              <thead>
                <tr>
                  <th>Aluno</th>
                  <th>Situação</th>
                  <th>Pontos (de {numberText(results.total_points)})</th>
                  {graded && <th>Nota na planilha</th>}
                  <th className="text-right">Respostas</th>
                </tr>
              </thead>
              <tbody>
                {results.students.map((student) => (
                  <StudentRow
                    key={student.student_user_id}
                    student={student}
                    graded={graded}
                    url={url}
                    busy={busy}
                    onRestore={() =>
                      run(async () => {
                        await restoreGrade(
                          activity.id,
                          student.student_user_id,
                        );
                        await reload();
                      })
                    }
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
        {graded && (
          <p className="mt-4 text-sm text-text">
            Para mudar uma nota à mão, use a coluna da atividade em{" "}
            <Link
              href={`/painel/notas?turma=${activity.course_id}`}
              className="link-texto"
            >
              Notas
            </Link>
            . O site não troca mais a nota que você ajustar.
          </p>
        )}
      </section>

      {results.delivered > 0 && (
        <QuestionStatsSection activity={activity} results={results} />
      )}
    </div>
  );
}

function situation({ attempts }: StudentResult): string {
  const last = attempts.at(-1);
  if (!last) return "Não começou";
  if (last.status === "em_andamento") return "Está respondendo";
  const when = last.submitted_at ? dateTimeText(last.submitted_at) : "";
  return last.status === "enviada"
    ? `Espera correção, entregue em ${when}`
    : `Entregue em ${when}`;
}

function StudentRow({
  student,
  graded,
  url,
  busy,
  onRestore,
}: {
  student: StudentResult;
  graded: boolean;
  url: string;
  busy: boolean;
  onRestore: () => void;
}) {
  const delivered = student.attempts.filter(
    ({ status }) => status !== "em_andamento",
  );
  const points = delivered.flatMap((attempt) => attempt.points ?? []);
  return (
    <tr>
      <td data-rotulo="Aluno" className="py-3 pr-4 font-medium text-text">
        {student.full_name}
      </td>
      <td data-rotulo="Situação" className="py-3 pr-4">
        {situation(student)}
      </td>
      <td data-rotulo="Pontos" className="py-3 pr-4 tabular-nums">
        {points.length > 0 && numberText(Math.max(...points))}
      </td>
      {graded && (
        <td data-rotulo="Nota na planilha" className="py-3 pr-4 tabular-nums">
          {student.score !== null && numberText(student.score)}
          {student.adjusted && (
            <span className="block text-sm text-secondary">
              Posta à mão.{" "}
              {delivered.length > 0 && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={onRestore}
                  className="link-texto"
                >
                  Voltar à do site
                  <span className="sr-only"> para {student.full_name}</span>
                </button>
              )}
            </span>
          )}
        </td>
      )}
      <td
        data-rotulo="Respostas"
        className="tabela-cartoes-acoes py-3 text-right"
      >
        <span className="inline-flex flex-wrap justify-end gap-2">
          {delivered.map((attempt) => (
            <Link
              key={attempt.id}
              href={`${url}&entrega=${attempt.id}`}
              className={`botao-mini ${
                attempt.status === "enviada"
                  ? "botao-principal"
                  : "botao-contorno"
              }`}
            >
              {attempt.status === "enviada" ? "Corrigir" : "Ver"}
              {delivered.length > 1 && ` a ${attempt.number}ª`}
              <span className="sr-only"> de {student.full_name}</span>
            </Link>
          ))}
        </span>
      </td>
    </tr>
  );
}

/** Quantos acertaram cada questão: mostra onde a turma travou. */
function QuestionStatsSection({
  activity,
  results,
}: {
  activity: StaffActivity;
  results: ActivityResults;
}) {
  return (
    <section aria-labelledby="titulo-por-questao" className="cartao p-5 sm:p-6">
      <h2
        id="titulo-por-questao"
        className="font-display text-xl font-semibold text-text"
      >
        Por questão
      </h2>
      <p className="mt-1 text-base text-text">
        Entre {countText(results.delivered, "entrega", "entregas")} da turma.
      </p>
      <ol className="mt-4 grid gap-x-10 gap-y-4 md:grid-cols-2">
        {results.questions.map((question, index) => {
          const isOpen = question.correct === null;
          const count = question.correct ?? question.answered;
          const share = count / results.delivered;
          return (
            <li key={question.question_id}>
              <p className="flex justify-between gap-4 text-[0.9375rem]">
                <span className="font-medium">Questão {index + 1}</span>
                <span className="tabular-nums">
                  {count} de {results.delivered}{" "}
                  {isOpen
                    ? count === 1
                      ? "respondeu"
                      : "responderam"
                    : count === 1
                      ? "acertou"
                      : "acertaram"}
                </span>
              </p>
              <span className="trilho" aria-hidden="true">
                <span
                  className="trilho-barra"
                  style={{ width: `${share * 100}%` }}
                />
              </span>
              {activity.questions[index]?.is_annulled && (
                <p className="mt-1 text-sm text-secondary">Anulada</p>
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
