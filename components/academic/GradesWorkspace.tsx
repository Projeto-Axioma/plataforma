"use client";

import GradesStaffView from "@/components/academic/GradesStaffView";
import GradesStudentView from "@/components/academic/GradesStudentView";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";

export default function GradesWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO", "MEMBRO", "ADM"]}
      friso={2}
      title="Notas, Desempenho e Google Sheets"
      subtitle="Boletim por questão ou avaliação para estudantes e lançamento integrado à planilha-espelho com pré-visualização de diff."
    >
      {(user) =>
        user.role === "ALUNO" ? <GradesStudentView /> : <GradesStaffView />
      }
    </PortalSectionFrame>
  );
}
