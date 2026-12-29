"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { getClassNotices } from "@/lib/activities";
import { dateTimeText } from "@/lib/date-time";
import { countText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

/** O que há de novo nas turmas da pessoa. O site não manda e-mail: o aviso é este. */
export default function ClassNotices() {
  const { data, errorMessage } = useLoaded(getClassNotices);

  if (!data) {
    // O resto do painel não depende dos avisos.
    return errorMessage ? (
      <p className="aviso aviso-atencao mb-6">
        Não foi possível carregar os avisos das turmas. Recarregue a página.
      </p>
    ) : null;
  }

  const notices: Array<{ key: string; content: ReactNode }> = [
    ...data.open_activities.map((activity) => ({
      key: `entregar-${activity.activity_id}`,
      content: (
        <>
          {activity.due_at
            ? `Para entregar até ${dateTimeText(activity.due_at)}: `
            : "Para fazer: "}
          <Link
            href={`/painel/atividades/${activity.activity_id}`}
            className="link-texto"
          >
            {activity.title}
          </Link>
          , de {activity.course_name}
        </>
      ),
    })),
    ...data.reviews.map((activity) => ({
      key: `corrigir-${activity.activity_id}`,
      content: (
        <>
          <Link
            href={`/painel/atividades/${activity.activity_id}?aba=respostas`}
            className="link-texto"
          >
            {activity.title}
          </Link>{" "}
          tem {countText(activity.waiting, "entrega", "entregas")} para corrigir
          em {activity.course_name}
        </>
      ),
    })),
    ...data.replies.map((reply) => ({
      key: `resposta-${reply.question_id}`,
      content: (
        <>
          Chegou resposta à sua pergunta{" "}
          <Link
            href={`/painel/duvidas/${reply.question_id}`}
            className="link-texto"
          >
            {reply.title}
          </Link>
        </>
      ),
    })),
    ...data.forum.map((forum) => ({
      key: `forum-${forum.course_id}`,
      content: (
        <>
          O{" "}
          <Link
            href={`/painel/duvidas?turma=${forum.course_id}`}
            className="link-texto"
          >
            fórum de {forum.course_name}
          </Link>{" "}
          tem{" "}
          {[
            forum.unanswered > 0 &&
              countText(
                forum.unanswered,
                "pergunta sem resposta",
                "perguntas sem resposta",
              ),
            forum.reported > 0 &&
              countText(
                forum.reported,
                "conversa com aviso de aluno",
                "conversas com aviso de aluno",
              ),
          ]
            .filter(Boolean)
            .join(" e ")}
        </>
      ),
    })),
  ];
  if (notices.length === 0) return null;

  return (
    <section
      aria-labelledby="titulo-avisos"
      className="painel mb-6 border-l-4 border-l-dados p-5 sm:p-6"
    >
      <h2
        id="titulo-avisos"
        className="font-display text-xl font-semibold text-text"
      >
        Avisos das turmas
      </h2>
      <ul className="mt-3 space-y-2 text-base leading-relaxed text-text [overflow-wrap:anywhere]">
        {notices.map(({ key, content }) => (
          <li key={key}>{content}</li>
        ))}
      </ul>
    </section>
  );
}
