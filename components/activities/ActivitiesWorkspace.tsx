"use client";

import StaffActivities from "@/components/activities/StaffActivities";
import StudentActivities from "@/components/activities/StudentActivities";
import CoursePicker from "@/components/academic/CoursePicker";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";

export default function ActivitiesWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO", "MEMBRO", "ADM"]}
      friso={2}
      title="Atividades online"
      subtitle="Listas, testes e provas que a turma responde pelo site."
    >
      {(user) =>
        user.role === "ALUNO" ? (
          <StudentActivities />
        ) : (
          <CoursePicker>
            {(course) => <StaffActivities courseId={course.id} />}
          </CoursePicker>
        )
      }
    </PortalSectionFrame>
  );
}
