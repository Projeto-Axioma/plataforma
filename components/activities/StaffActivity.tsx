"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";
import ActivityQuestions from "@/components/activities/ActivityQuestions";
import ActivityResponses from "@/components/activities/ActivityResponses";
import ActivityRules from "@/components/activities/ActivityRules";
import type { ActivityHeading } from "@/components/activities/ActivityWorkspace";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  deleteActivity,
  getActivity,
  publishActivity,
  type StaffActivity as Activity,
} from "@/lib/activities";
import { activityStatus, ruleSentences } from "@/lib/activity-text";
import { errorText } from "@/lib/api";
import { useLoaded } from "@/lib/use-loaded";

const TABS = {
  questoes: "Questões",
  regras: "Regras",
  respostas: "Respostas da turma",
};

type Tab = keyof typeof TABS;

/** Uma atividade, para quem dá aula: questões, regras, publicação e respostas. */
export default function StaffActivity({
  activityId,
  onHeading,
}: {
  activityId: string;
  onHeading: (heading: ActivityHeading) => void;
}) {
  const router = useRouter();
  const wantedTab = useSearchParams().get("aba");
  const tab: Tab =
    wantedTab && Object.hasOwn(TABS, wantedTab)
      ? (wantedTab as Tab)
      : "questoes";

  const load = useCallback(async () => {
    const activity = await getActivity(activityId);
    onHeading(activity);
    return activity;
  }, [activityId, onHeading]);
  const { data: activity, setData, errorMessage, reload } = useLoaded(load);

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  if (!activity) {
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;
  }

  function show(updated: Activity) {
    setData(updated);
    onHeading(updated);
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setFeedback(null);
    setActionError(null);
    try {
      await action();
    } catch (error) {
      setActionError(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  function handlePublish({ id, title, grading }: Activity) {
    const column =
      grading === "sem_nota"
        ? ""
        : ` As notas vão para a coluna "${title}" da planilha da turma.`;
    if (!window.confirm(`Publicar para a turma?${column}`)) return;
    run(async () => {
      show(await publishActivity(id));
      setFeedback("Publicada. A atividade já aparece no painel dos alunos.");
    });
  }

  function handleDelete({ id, title, course_id }: Activity) {
    if (!window.confirm(`Apagar "${title}"? As questões vão junto.`)) return;
    run(async () => {
      await deleteActivity(id);
      router.push(`/painel/atividades?turma=${course_id}`);
    });
  }

  return (
    <div className="space-y-6">
      <section aria-label="Situação da atividade" className="cartao p-5 sm:p-6">
        <p className="font-display text-xl font-semibold text-text">
          {activityStatus(activity)}
        </p>
        <ul className="mt-2 max-w-3xl space-y-1 text-base leading-relaxed text-text">
          {ruleSentences(activity).map((sentence) => (
            <li key={sentence}>{sentence}</li>
          ))}
        </ul>
        <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3 empty:hidden">
          {!activity.published &&
            (activity.questions.length > 0 ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => handlePublish(activity)}
                className="botao botao-pequeno botao-principal"
              >
                Publicar para a turma
              </button>
            ) : (
              <p className="text-base text-secondary">
                A turma ainda não vê a atividade. Para publicar, escreva pelo
                menos uma questão.
              </p>
            ))}
          {!activity.has_attempts && (
            <button
              type="button"
              disabled={busy}
              onClick={() => handleDelete(activity)}
              className="link-texto text-base"
            >
              Apagar atividade
            </button>
          )}
        </div>
        {feedback && (
          <p role="status" className="aviso aviso-ok mt-4">
            {feedback}
          </p>
        )}
        {actionError && (
          <p role="alert" className="aviso aviso-erro mt-4">
            {actionError}
          </p>
        )}
      </section>

      <nav aria-label="Partes da atividade" className="flex flex-wrap gap-2">
        {Object.entries(TABS).map(([key, label]) => (
          <Link
            key={key}
            href={`/painel/atividades/${activity.id}?aba=${key}`}
            scroll={false}
            aria-current={key === tab ? "page" : undefined}
            className={`botao-mini ${
              key === tab ? "botao-principal" : "botao-contorno"
            }`}
          >
            {label}
            {key === "questoes" && ` (${activity.questions.length})`}
          </Link>
        ))}
      </nav>

      {tab === "questoes" && (
        <ActivityQuestions activity={activity} onActivity={show} />
      )}
      {tab === "regras" && (
        <ActivityRules activity={activity} onActivity={show} />
      )}
      {tab === "respostas" && (
        <ActivityResponses activity={activity} onActivity={show} />
      )}
    </div>
  );
}
