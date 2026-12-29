"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";
import GradingFieldset from "@/components/activities/GradingFieldset";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  createActivity,
  listCourseActivities,
  type ActivityGrading,
  type ActivityKind,
  type CourseActivities,
  type StaffActivityItem,
} from "@/lib/activities";
import {
  ACTIVITY_KIND_LABELS,
  activityStatus,
  GRADING_CHOICES,
} from "@/lib/activity-text";
import { errorText } from "@/lib/api";
import { countText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

/** Atividades de uma turma, para quem dá aula. */
export default function StaffActivities({ courseId }: { courseId: string }) {
  const { data, errorMessage, reload } = useLoaded(
    useCallback(() => listCourseActivities(courseId), [courseId]),
  );
  const [creating, setCreating] = useState(false);

  if (!data) return <ParteCarregando erro={errorMessage} aoTentar={reload} />;

  return (
    <>
      <p className="max-w-3xl text-base leading-relaxed text-text">
        Usar é opcional. Quem prefere aplicar em papel continua lançando as
        notas em{" "}
        <Link href={`/painel/notas?turma=${courseId}`} className="link-texto">
          Notas
        </Link>
        . Aqui o site corrige as questões objetivas e, se a atividade vale nota,
        leva o resultado para a planilha da turma.
      </p>

      {creating ? (
        <NewActivityForm
          courseId={courseId}
          onCancel={() => setCreating(false)}
        />
      ) : (
        <button
          type="button"
          onClick={() => setCreating(true)}
          className="botao botao-pequeno botao-principal mt-6"
        >
          Criar atividade
        </button>
      )}

      <section
        aria-labelledby="titulo-atividades"
        className="cartao mt-6 p-5 sm:p-6"
      >
        <h2
          id="titulo-atividades"
          className="font-display text-xl font-semibold text-text"
        >
          Atividades de {data.course_name}
        </h2>
        {data.activities.length === 0 ? (
          <p className="mt-4 text-base text-text">
            Esta turma ainda não tem atividade online.
          </p>
        ) : (
          <ul className="mt-4 space-y-3">
            {data.activities.map((activity) => (
              <ActivityItem
                key={activity.id}
                activity={activity}
                enrolled={data.enrolled_count}
              />
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

function ActivityItem({
  activity,
  enrolled,
}: {
  activity: StaffActivityItem;
  enrolled: CourseActivities["enrolled_count"];
}) {
  const url = `/painel/atividades/${activity.id}`;
  const grading = GRADING_CHOICES.find(
    ({ value }) => value === activity.grading,
  );
  return (
    <li className="cartao-item flex flex-wrap items-start justify-between gap-x-6 gap-y-2 p-4">
      <div className="min-w-0 basis-80 grow [overflow-wrap:anywhere]">
        <Link href={url} className="link-texto text-lg">
          {activity.title}
        </Link>
        <p className="mt-1.5 text-[0.9375rem] text-text">
          {ACTIVITY_KIND_LABELS[activity.kind]} com{" "}
          {countText(activity.question_count, "questão", "questões")}.{" "}
          {grading?.label}.
        </p>
        {activity.published && (
          <p className="text-[0.9375rem] text-text">
            {activity.students_delivered} de{" "}
            {countText(enrolled, "aluno", "alunos")}{" "}
            {activity.students_delivered === 1 ? "entregou" : "entregaram"}.{" "}
            {activity.waiting_review > 0 && (
              <Link href={`${url}?aba=respostas`} className="link-texto">
                {countText(activity.waiting_review, "entrega", "entregas")} para
                corrigir
              </Link>
            )}
          </p>
        )}
      </div>
      <span
        className={`etiqueta text-secondary ${
          !activity.published
            ? "border-dados/50 bg-dados/20"
            : activity.closed
              ? "border-secondary/25"
              : "border-computacao/40 bg-computacao/15"
        }`}
      >
        {activityStatus(activity)}
      </span>
    </li>
  );
}

/** O mínimo para começar. O resto tem valor padrão e se muda na própria atividade. */
function NewActivityForm({
  courseId,
  onCancel,
}: {
  courseId: string;
  onCancel: () => void;
}) {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<ActivityKind>("lista");
  const [grading, setGrading] = useState<ActivityGrading>("acertos");
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setErrorMessage(null);
    try {
      const activity = await createActivity(courseId, {
        title,
        kind,
        grading,
        instructions: "",
        weight: 1,
        max_score: 10,
        column_id: null,
        missing_counts_zero: false,
        opens_at: null,
        due_at: null,
        time_limit_minutes: null,
        max_attempts: 1,
        feedback: "ao_entregar",
      });
      router.push(`/painel/atividades/${activity.id}`);
    } catch (error) {
      setErrorMessage(errorText(error));
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      aria-labelledby="titulo-nova-atividade"
      className="cartao mt-6 p-5 sm:p-6"
    >
      <h2
        id="titulo-nova-atividade"
        className="font-display text-xl font-semibold text-text"
      >
        Nova atividade
      </h2>
      <div className="mt-4 grid gap-4 sm:grid-cols-[2fr_1fr]">
        <label>
          <span className="rotulo-campo mb-1.5">Título</span>
          <input
            type="text"
            required
            autoFocus
            minLength={2}
            maxLength={140}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Lista 2: probabilidade condicional"
            className="campo-compacto"
          />
        </label>
        <label>
          <span className="rotulo-campo mb-1.5">Formato</span>
          <select
            value={kind}
            onChange={(event) => setKind(event.target.value as ActivityKind)}
            className="campo-compacto"
          >
            {Object.entries(ACTIVITY_KIND_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="mt-5">
        <GradingFieldset value={grading} onChange={setGrading} />
      </div>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMessage}
        </p>
      )}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={busy}
          className="botao botao-pequeno botao-principal"
        >
          {busy ? "Criando..." : "Criar e escrever as questões"}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="botao botao-pequeno botao-contorno"
        >
          Cancelar
        </button>
      </div>
      <p className="mt-3 text-sm text-text">
        A turma só vê a atividade depois que você a publicar. Peso, prazo, tempo
        e tentativas ficam nas regras dela.
      </p>
    </form>
  );
}
