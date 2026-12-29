"use client";

import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import MyPhone from "@/components/attendance/MyPhone";
import { ParteCarregando } from "@/components/painel/PainelUI";
import { ATTENDANCE_STATUS_META } from "@/lib/academic-labels";
import { getMyAttendance } from "@/lib/api";
import { dateText } from "@/lib/date-time";
import { useLoaded } from "@/lib/use-loaded";

function StudentFrequency() {
  const {
    data: attendance,
    errorMessage,
    reload,
  } = useLoaded(getMyAttendance);

  if (!attendance) {
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;
  }
  if (attendance.courses.length === 0) {
    return (
      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 text-sm text-text/75">
        Você ainda não possui vínculo ativo em uma turma nesta edição.
      </section>
    );
  }
  return attendance.courses.map((course) => (
    <section
      key={course.course_id}
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-4">
        <div>
          <h2 className="font-display text-2xl font-semibold text-text">
            {course.course_name}
          </h2>
          <p className="mt-1 text-sm text-secondary">
            Frequência individual
          </p>
        </div>
        <div className="text-right">
          <p className="font-display text-3xl font-semibold text-secondary">
            {course.frequency_pct.toFixed(1)}%
          </p>
        </div>
      </div>

      <div className="mt-4 h-2.5 w-full overflow-hidden bg-surface">
        <div
          className="h-full bg-computacao"
          style={{ width: `${Math.min(100, course.frequency_pct)}%` }}
        />
      </div>

      {course.dropout_alert && (
        <div
          role="status"
          className="mt-4 rounded-tr-[1.25rem] border border-dados bg-dados/20 px-4 py-3 text-sm font-medium text-secondary"
        >
          Atenção: foram registradas 2 faltas seguidas. Caso precise
          justificar ausências, procure a equipe do projeto.
        </div>
      )}

      <ul className="mt-5 divide-y divide-secondary/10">
        {course.sessions.map((item) => {
          const statusMeta = item.attendance_status
            ? ATTENDANCE_STATUS_META[item.attendance_status]
            : null;
          return (
            <li
              key={item.session_id}
              className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
            >
              <div>
                <p className="font-semibold text-secondary">
                  {item.topic}
                </p>
                <p className="text-sm text-text/70">
                  {dateText(item.session_date)} ·{" "}
                  {item.session_status === "aberta"
                    ? "Chamada aberta"
                    : "Chamada encerrada"}
                </p>
              </div>
              {statusMeta ? (
                <span
                  className={`rounded-tl-[0.6rem] border px-3 py-0.5 text-sm font-medium ${statusMeta.badgeClass}`}
                >
                  {statusMeta.label}
                </span>
              ) : (
                <span className="rounded-tl-[0.6rem] border border-secondary/20 bg-surface px-3 py-0.5 text-sm text-secondary">
                  Aguardando marcação
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  ));
}

export default function StudentAttendanceWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO"]}
      friso={0}
      title="Presença"
      subtitle="Cadastre o seu celular uma vez e marque a presença pelo QR Code da sala. Aqui você também acompanha a sua frequência."
    >
      {() => (
        <div className="space-y-6">
          <MyPhone />
          <StudentFrequency />
        </div>
      )}
    </PortalSectionFrame>
  );
}
