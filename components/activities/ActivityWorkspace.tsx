"use client";

import { useState } from "react";
import StaffActivity from "@/components/activities/StaffActivity";
import StudentActivity from "@/components/activities/StudentActivity";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import type { ActivityKind } from "@/lib/activities";
import { ACTIVITY_KIND_LABELS } from "@/lib/activity-text";

/** O que a página diz no topo, assim que a atividade carrega. */
export interface ActivityHeading {
  title: string;
  kind: ActivityKind;
  course_id: string;
  course_name: string;
}

export default function ActivityWorkspace({
  activityId,
}: {
  activityId: string;
}) {
  const [heading, setHeading] = useState<ActivityHeading | null>(null);

  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO", "MEMBRO", "ADM"]}
      friso={2}
      title={heading?.title ?? "Atividade"}
      subtitle={
        heading
          ? `${ACTIVITY_KIND_LABELS[heading.kind]} de ${heading.course_name}`
          : ""
      }
      parent={{
        href: `/painel/atividades${heading ? `?turma=${heading.course_id}` : ""}`,
        texto: "Todas as atividades",
      }}
    >
      {(user) =>
        user.role === "ALUNO" ? (
          <StudentActivity activityId={activityId} onHeading={setHeading} />
        ) : (
          <StaffActivity activityId={activityId} onHeading={setHeading} />
        )
      }
    </PortalSectionFrame>
  );
}
