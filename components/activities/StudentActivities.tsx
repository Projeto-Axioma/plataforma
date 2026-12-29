"use client";

import Link from "next/link";
import { ParteCarregando } from "@/components/painel/PainelUI";
import { listMyActivities, type StudentActivityItem } from "@/lib/activities";
import {
  ACTIVITY_KIND_LABELS,
  gradeFromPoints,
  pointsText,
} from "@/lib/activity-text";
import { dateTimeText } from "@/lib/date-time";
import { numberText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

const isPending = (activity: StudentActivityItem) =>
  activity.phase === "aberta" &&
  (activity.in_progress || activity.attempts_used === 0);

const SECTIONS: Array<{
  title: string;
  includes: (activity: StudentActivityItem) => boolean;
}> = [
  { title: "Para fazer", includes: isPending },
  { title: "Em breve", includes: ({ phase }) => phase === "em_breve" },
  {
    title: "Entregues e encerradas",
    includes: (activity) =>
      !isPending(activity) && activity.phase !== "em_breve",
  },
];

/** Atividades das turmas do aluno. */
export default function StudentActivities() {
  const {
    data: activities,
    errorMessage,
    reload,
  } = useLoaded(listMyActivities);

  if (!activities) {
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;
  }
  if (activities.length === 0) {
    return (
      <p className="cartao p-5 text-base text-text sm:p-6">
        Sua turma ainda não tem atividade online. Quando um professor publicar
        uma, ela aparece aqui e no início do painel.
      </p>
    );
  }

  const courses = new Set(activities.map(({ course_id }) => course_id));
  return (
    <div className="space-y-6">
      {SECTIONS.map(({ title, includes }) => {
        const items = activities.filter(includes);
        return (
          items.length > 0 && (
            <section
              key={title}
              aria-label={title}
              className="cartao p-5 sm:p-6"
            >
              <h2 className="font-display text-xl font-semibold text-text">
                {title}
              </h2>
              <ul className="mt-4 space-y-3">
                {items.map((activity) => (
                  <ActivityItem
                    key={activity.id}
                    activity={activity}
                    showCourse={courses.size > 1}
                  />
                ))}
              </ul>
            </section>
          )
        );
      })}
    </div>
  );
}

function situation(activity: StudentActivityItem): string {
  const { due_at, opens_at, best_points, max_score, total_points } = activity;
  if (activity.phase === "em_breve" && opens_at) {
    return `Abre em ${dateTimeText(opens_at)}.`;
  }
  if (isPending(activity)) {
    const deadline = due_at
      ? `Entrega até ${dateTimeText(due_at)}.`
      : "Sem prazo.";
    return activity.in_progress
      ? `Você começou e ainda não entregou. ${deadline}`
      : deadline;
  }
  if (activity.attempts_used === 0) {
    return `Você não entregou. O prazo acabou em ${due_at ? dateTimeText(due_at) : ""}.`;
  }
  if (best_points === null) return "Entregue. A correção ainda não saiu.";
  const points = `Você fez ${numberText(best_points)} de ${pointsText(total_points)}`;
  return max_score === null
    ? `${points}.`
    : `${points}: nota ${numberText(gradeFromPoints(best_points, total_points, max_score))} de ${numberText(max_score)}.`;
}

function ActivityItem({
  activity,
  showCourse,
}: {
  activity: StudentActivityItem;
  showCourse: boolean;
}) {
  return (
    <li className="cartao-item p-4 [overflow-wrap:anywhere]">
      <Link
        href={`/painel/atividades/${activity.id}`}
        className="link-texto text-lg"
      >
        {activity.title}
      </Link>
      <p className="mt-1.5 text-[0.9375rem] text-secondary">
        {ACTIVITY_KIND_LABELS[activity.kind]}
        {showCourse && ` de ${activity.course_name}`}
      </p>
      <p className="text-base text-text">{situation(activity)}</p>
    </li>
  );
}
