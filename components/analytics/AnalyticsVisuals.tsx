"use client";

import type {
  AttendanceEvolutionPanel,
  DemographicSlice,
  EditionComparisonItem,
  ExtensionHoursPanel,
  FunnelAndDemographicsPanel,
  GradeDistributionPanel,
} from "@/lib/api";

function formatNumber(value: number | null, decimals = 1): string {
  if (value === null || Number.isNaN(value)) return "—";
  return value.toFixed(decimals).replace(".", ",");
}

function formatDateBr(isoDate: string): string {
  const parts = isoDate.split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}`;
}

const BUCKET_TONES = [
  "bg-fisica",
  "bg-fisica/75",
  "bg-secondary",
  "bg-computacao",
  "bg-primary",
];

const FUNNEL_TONES = [
  "bg-secondary",
  "bg-matematica",
  "bg-computacao",
  "bg-primary",
];

export function GradeHistogramPanel({
  grades,
}: {
  grades: GradeDistributionPanel;
}) {
  const maxCount = Math.max(...grades.buckets.map((b) => b.count), 1);

  return (
    <section
      aria-labelledby="titulo-histograma-notas"
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.08em] text-secondary">
            Painel 1 · Desempenho Acadêmico
          </p>
          <h2
            id="titulo-histograma-notas"
            className="mt-1 font-display text-2xl font-semibold text-text"
          >
            Distribuição de notas (0 a 10)
          </h2>
          <p className="mt-1 text-sm text-secondary">
            Histograma em tempo real das médias ponderadas por aluno matriculado.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">Média</p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {formatNumber(grades.mean, 2)}
            </p>
          </div>
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">Mediana</p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {formatNumber(grades.median, 2)}
            </p>
          </div>
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">
              Desvio-padrão
            </p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {formatNumber(grades.stddev, 2)}
            </p>
          </div>
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">Amostra</p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {grades.sample_size}
            </p>
          </div>
        </div>
      </div>

      {grades.u_shape_alert ? (
        <div
          role="alert"
          className="mt-5 rounded-tr-[1.25rem] border border-fisica/45 bg-fisica/10 px-4 py-3 text-sm text-text"
        >
          <span className="font-semibold text-fisica">
            Alerta de polarização em U:
          </span>{" "}
          ao menos 50% das médias concentradas nos extremos (0–2 e 8–10). Recomenda-se
          revisar nivelamento e acompanhamento de monitoria.
        </div>
      ) : null}

      {grades.suppressed ? (
        <div className="mt-6 rounded-tr-[1.25rem] border border-dashed border-secondary/25 bg-surface p-6 text-sm text-secondary">
          Dados ocultos: menos de 5 alunos
        </div>
      ) : grades.sample_size === 0 ? (
        <div className="mt-6 rounded-tr-[1.25rem] border border-dashed border-secondary/25 bg-surface p-6 text-sm text-secondary">
          Ainda não há avaliações com notas lançadas para o recorte selecionado.
          Assim que as notas forem registradas, as colunas serão atualizadas.
        </div>
      ) : (
        <div className="mt-6 rounded-tr-[1.5rem] border border-secondary/15 bg-surface p-5">
          <div
            className="grid grid-cols-5 items-end gap-3 sm:gap-5"
            role="list"
            aria-label="Histograma de notas por faixa"
          >
            {grades.buckets.map((bucket, idx) => {
              const barPct =
                bucket.count > 0
                  ? Math.max((bucket.count / maxCount) * 100, 8)
                  : 0;
              return (
                <div
                  key={bucket.label}
                  role="listitem"
                  className="flex flex-col items-center gap-2"
                >
                  <p className="text-center text-xs font-medium tabular-nums text-secondary">
                    <span className="font-semibold text-text">
                      {bucket.count}
                    </span>{" "}
                    <span className="hidden sm:inline">
                      ({formatNumber(bucket.pct, 1)}%)
                    </span>
                  </p>
                  <div className="flex h-40 w-full items-end rounded-t-lg border-b border-secondary/20 bg-background/60 px-1.5 sm:px-3">
                    <div
                      className={`w-full rounded-t-[0.65rem] transition-all duration-300 ${BUCKET_TONES[idx] ?? "bg-secondary"}`}
                      style={{ height: `${barPct}%` }}
                      aria-label={`Faixa ${bucket.label}: ${bucket.count} alunos (${formatNumber(bucket.pct, 1)}%)`}
                    />
                  </div>
                  <span className="font-display text-xs font-semibold tabular-nums text-text sm:text-sm">
                    {bucket.label}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}

export function AttendanceEvolutionPanelView({
  attendance,
}: {
  attendance: AttendanceEvolutionPanel;
}) {
  return (
    <section
      aria-labelledby="titulo-evolucao-frequencia"
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.08em] text-secondary">
            Painel 2 · Permanência nos Sábados
          </p>
          <h2
            id="titulo-evolucao-frequencia"
            className="mt-1 font-display text-2xl font-semibold text-text"
          >
            Evolução de frequência e retenção por turma
          </h2>
          <p className="mt-1 text-sm text-secondary">
            Meta institucional de {formatNumber(attendance.threshold_pct, 0)}% de
            presença (incluindo faltas justificadas) para certificação.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">Encontros</p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {attendance.sessions_held}
            </p>
          </div>
          <div className="rounded-tr-[1rem] border border-primary/35 bg-primary/10 px-3 py-2">
            <p className="text-[11px] font-semibold text-primary">
              Aptos (≥ 75%)
            </p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {attendance.eligible_count}
            </p>
          </div>
          <div className="rounded-tr-[1rem] border border-fisica/35 bg-fisica/10 px-3 py-2">
            <p className="text-[11px] font-semibold text-fisica">
              Alertas (&lt; 75%)
            </p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {attendance.dropout_alert_count}
            </p>
          </div>
        </div>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-surface p-5">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h3 className="font-display text-base font-semibold text-text">
              Sábado a sábado
            </h3>
            <span className="text-xs font-medium text-secondary">
              Linha tracejada = {formatNumber(attendance.threshold_pct, 0)}%
            </span>
          </div>

          {attendance.by_session.length === 0 ? (
            <p className="text-sm text-secondary">
              Nenhuma chamada encerrada ou com registros até o momento.
            </p>
          ) : (
            <div className="space-y-3">
              {attendance.by_session.map((pt, idx) => {
                const belowThreshold =
                  pt.total_records > 0 && pt.attendance_pct < attendance.threshold_pct;
                return (
                  <div
                    key={`${pt.course_id}-${pt.session_date}-${idx}`}
                    className="space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="truncate font-medium text-text">
                        <span className="font-semibold tabular-nums">
                          {formatDateBr(pt.session_date)}
                        </span>{" "}
                        · {pt.course_name}
                      </span>
                      <span className="shrink-0 tabular-nums text-secondary">
                        {pt.present_count + pt.justified_count}/{pt.total_records}{" "}
                        ·{" "}
                        <strong
                          className={
                            belowThreshold ? "text-fisica" : "text-primary"
                          }
                        >
                          {formatNumber(pt.attendance_pct, 1)}%
                        </strong>
                      </span>
                    </div>
                    <div className="relative h-3 w-full overflow-hidden rounded-full bg-background">
                      <div
                        className={`h-full rounded-full transition-all duration-300 ${belowThreshold ? "bg-fisica" : "bg-primary"}`}
                        style={{
                          width: `${Math.min(Math.max(pt.attendance_pct, 0), 100)}%`,
                        }}
                      />
                      <span
                        aria-hidden="true"
                        className="absolute inset-y-0 w-px border-l border-dashed border-text/60"
                        style={{ left: `${attendance.threshold_pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-surface p-5">
          <h3 className="mb-4 font-display text-base font-semibold text-text">
            Resumo por turma
          </h3>

          {attendance.by_course.length === 0 ? (
            <p className="text-sm text-secondary">
              Nenhuma turma cadastrada para este recorte.
            </p>
          ) : (
            <div className="space-y-3">
              {attendance.by_course.map((course) => {
                const belowThreshold =
                  course.sessions_held > 0 &&
                  course.attendance_rate_pct < attendance.threshold_pct;
                return (
                  <div
                    key={course.course_id}
                    className="rounded-tr-[1rem] border border-secondary/15 bg-background p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-display text-sm font-semibold text-text">
                          {course.course_name}
                        </p>
                        <p className="text-xs text-secondary">
                          {course.modality === "extensivo"
                            ? "Curso longo"
                            : "Minicurso"}{" "}
                          · {course.enrolled_count} matriculado(s) ·{" "}
                          {course.sessions_held} encontro(s)
                        </p>
                      </div>
                      <div className="text-right tabular-nums">
                        <p
                          className={`font-display text-base font-semibold ${belowThreshold ? "text-fisica" : "text-primary"}`}
                        >
                          {formatNumber(course.attendance_rate_pct, 1)}%
                        </p>
                        <p className="text-[11px] text-secondary">
                          {course.eligible_count} apto(s) ·{" "}
                          {course.dropout_alert_count} alerta(s)
                        </p>
                      </div>
                    </div>
                    <div className="relative mt-2.5 h-2 w-full overflow-hidden rounded-full bg-surface">
                      <div
                        className={`h-full rounded-full ${belowThreshold ? "bg-fisica" : "bg-computacao"}`}
                        style={{
                          width: `${Math.min(Math.max(course.attendance_rate_pct, 0), 100)}%`,
                        }}
                      />
                      <span
                        aria-hidden="true"
                        className="absolute inset-y-0 w-px border-l border-dashed border-text/60"
                        style={{ left: `${attendance.threshold_pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function DemographicGroup({
  title,
  slices,
  barColorClass,
  suppressed = false,
}: {
  title: string;
  slices: DemographicSlice[];
  barColorClass: string;
  suppressed?: boolean;
}) {
  return (
    <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-background p-4">
      <h4 className="font-display text-sm font-semibold text-text">{title}</h4>
      {suppressed && (
        <p className="mt-3 text-xs text-secondary">
          Dados ocultos: menos de 5 alunos
        </p>
      )}
      <div className="mt-3 space-y-2.5">
        {slices.map((slice) => (
          <div key={slice.key} className="space-y-1">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="text-secondary">{slice.label}</span>
              <span className="font-semibold tabular-nums text-text">
                {slice.count} ({formatNumber(slice.pct, 1)}%)
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-surface">
              <div
                className={`h-full rounded-full transition-all duration-300 ${barColorClass}`}
                style={{ width: `${Math.min(Math.max(slice.pct, 0), 100)}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function FunnelAndDemographicsPanelView({
  funnel,
}: {
  funnel: FunnelAndDemographicsPanel;
}) {
  return (
    <section
      aria-labelledby="titulo-funil-demografia"
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8"
    >
      <p className="text-xs font-semibold uppercase tracking-[0.08em] text-secondary">
        Painel 3 · Conversão e Perfil Estudantil
      </p>
      <h2
        id="titulo-funil-demografia"
        className="mt-1 font-display text-2xl font-semibold text-text"
      >
        Funil de seleção até certificação e demografia
      </h2>
      <p className="mt-1 text-sm text-secondary">
        Indicadores agregados sem dados pessoais identificáveis dos candidatos.
      </p>

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-surface p-5 lg:col-span-5">
          <h3 className="font-display text-base font-semibold text-text">
            Etapas de permanência
          </h3>
          <div className="mt-4 space-y-4">
            {funnel.stages.map((stage, idx) => (
              <div key={stage.key} className="space-y-1.5">
                <div className="flex items-center justify-between gap-2 text-sm">
                  <span className="font-medium text-text">{stage.label}</span>
                  <span className="tabular-nums text-secondary">
                    <strong className="text-text">{stage.count}</strong> (
                    {formatNumber(stage.pct_of_applicants, 1)}%)
                  </span>
                </div>
                <div className="h-3.5 w-full overflow-hidden rounded-full bg-background">
                  <div
                    className={`h-full rounded-full transition-all duration-300 ${FUNNEL_TONES[idx] ?? "bg-secondary"}`}
                    style={{
                      width: `${Math.min(Math.max(stage.pct_of_applicants, 0), 100)}%`,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3 lg:col-span-7">
          <DemographicGroup
            title="Rede de ensino"
            slices={funnel.school_type}
            barColorClass="bg-matematica"
            suppressed={funnel.demographics_suppressed}
          />
          <DemographicGroup
            title="Série escolar"
            slices={funnel.grade_level}
            barColorClass="bg-computacao"
            suppressed={funnel.demographics_suppressed}
          />
          <DemographicGroup
            title="Vínculo de ingresso"
            slices={funnel.entry_type}
            barColorClass="bg-primary"
            suppressed={funnel.demographics_suppressed}
          />
        </div>
      </div>
    </section>
  );
}

export function ExtensionHoursPanelView({
  extensionHours,
}: {
  extensionHours: ExtensionHoursPanel;
}) {
  const maxMemberHours = Math.max(
    ...extensionHours.by_member.map((m) => m.total_hours),
    1,
  );

  return (
    <section
      aria-labelledby="titulo-horas-extensao"
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.08em] text-secondary">
            Painel 4 · Prestação de Contas CIE
          </p>
          <h2
            id="titulo-horas-extensao"
            className="mt-1 font-display text-2xl font-semibold text-text"
          >
            Horas de extensão por membro e categoria
          </h2>
          <p className="mt-1 text-sm text-secondary">
            Inclui o histórico completo de ex-integrantes e colaboradores
            desativados na edição.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">
              Total acumulado
            </p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {formatNumber(extensionHours.total_hours, 1)} h
            </p>
          </div>
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">
              Lançamentos
            </p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {extensionHours.total_logs}
            </p>
          </div>
          <div className="rounded-tr-[1rem] border border-secondary/15 bg-surface px-3 py-2">
            <p className="text-[11px] font-semibold text-secondary">
              Membros ativos
            </p>
            <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-text">
              {extensionHours.active_members_count}
            </p>
          </div>
        </div>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-surface p-5">
          <h3 className="mb-4 font-display text-base font-semibold text-text">
            Distribuição por categoria
          </h3>
          <div className="space-y-3">
            {extensionHours.by_category.map((cat) => (
              <div key={cat.category} className="space-y-1">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-text">{cat.label}</span>
                  <span className="tabular-nums text-secondary">
                    <strong className="text-text">
                      {formatNumber(cat.total_hours, 1)} h
                    </strong>{" "}
                    ({formatNumber(cat.pct, 1)}% · {cat.logs_count} reg.)
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-background">
                  <div
                    className="h-full rounded-full bg-computacao transition-all duration-300"
                    style={{
                      width: `${Math.min(Math.max(cat.pct, 0), 100)}%`,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-surface p-5">
          <h3 className="mb-4 font-display text-base font-semibold text-text">
            Carga horária por membro
          </h3>
          {extensionHours.by_member.length === 0 ? (
            <p className="text-sm text-secondary">
              Nenhuma hora de extensão registrada para esta edição ainda.
            </p>
          ) : (
            <div className="space-y-3">
              {extensionHours.by_member.map((member) => {
                const widthPct = (member.total_hours / maxMemberHours) * 100;
                return (
                  <div key={member.member_user_id} className="space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="flex items-center gap-2 font-medium text-text">
                        <span>{member.member_name}</span>
                        {!member.is_active ? (
                          <span className="rounded-full border border-fisica/35 bg-fisica/10 px-2 py-0.5 text-[10px] font-semibold text-fisica">
                            Inativo
                          </span>
                        ) : null}
                      </span>
                      <span className="tabular-nums text-secondary">
                        <strong className="text-text">
                          {formatNumber(member.total_hours, 1)} h
                        </strong>{" "}
                        · {member.logs_count} reg.
                      </span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-background">
                      <div
                        className={`h-full rounded-full transition-all duration-300 ${member.is_active ? "bg-primary" : "bg-secondary/60"}`}
                        style={{
                          width: `${Math.min(Math.max(widthPct, 0), 100)}%`,
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

export function EditionsComparisonPanelView({
  editions,
  currentEditionId,
}: {
  editions: EditionComparisonItem[];
  currentEditionId: string;
}) {
  const maxApplicants = Math.max(
    ...editions.map((ed) => ed.applicants_count),
    1,
  );
  const maxHours = Math.max(
    ...editions.map((ed) => ed.total_extension_hours),
    1,
  );

  return (
    <section
      aria-labelledby="titulo-comparacao-edicoes"
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8"
    >
      <p className="text-xs font-semibold uppercase tracking-[0.08em] text-secondary">
        Painel 5 · Série Histórica
      </p>
      <h2
        id="titulo-comparacao-edicoes"
        className="mt-1 font-display text-2xl font-semibold text-text"
      >
        Comparação entre edições do Projeto Axioma
      </h2>
      <p className="mt-1 text-sm text-secondary">
        Evolução comparativa de alcance, retenção, desempenho acadêmico e horas
        dedicadas.
      </p>

      {editions.length === 0 ? (
        <p className="mt-4 text-sm text-secondary">
          Nenhuma edição encontrada na base histórica.
        </p>
      ) : (
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {editions.map((ed) => {
            const isSelected = ed.edition_id === currentEditionId;
            const applicantsPct = (ed.applicants_count / maxApplicants) * 100;
            const hoursPct = (ed.total_extension_hours / maxHours) * 100;

            return (
              <article
                key={ed.edition_id}
                className={`rounded-tr-[1.5rem] border p-5 ${isSelected ? "border-primary/45 bg-primary/5" : "border-secondary/15 bg-surface"}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="font-display text-lg font-semibold text-text">
                      {ed.code} · {ed.title}
                    </h3>
                    <p className="text-xs text-secondary">
                      Status: {ed.status}
                    </p>
                  </div>
                  {isSelected ? (
                    <span className="rounded-full bg-primary/15 px-2.5 py-0.5 text-xs font-semibold text-primary">
                      Em análise
                    </span>
                  ) : null}
                </div>

                <div className="mt-4 space-y-3 text-xs">
                  <div className="space-y-1">
                    <div className="flex justify-between tabular-nums">
                      <span className="text-secondary">
                        Inscritos / Matriculados
                      </span>
                      <span className="font-semibold text-text">
                        {ed.applicants_count} / {ed.enrolled_count}
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-background">
                      <div
                        className="h-full rounded-full bg-matematica"
                        style={{
                          width: `${Math.min(Math.max(applicantsPct, 0), 100)}%`,
                        }}
                      />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <div className="flex justify-between tabular-nums">
                      <span className="text-secondary">
                        Retenção (≥ 75% frequência)
                      </span>
                      <span className="font-semibold text-text">
                        {ed.eligible_count} ({formatNumber(ed.retention_pct, 1)}
                        %)
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-background">
                      <div
                        className="h-full rounded-full bg-primary"
                        style={{
                          width: `${Math.min(Math.max(ed.retention_pct, 0), 100)}%`,
                        }}
                      />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <div className="flex justify-between tabular-nums">
                      <span className="text-secondary">
                        Horas de extensão
                      </span>
                      <span className="font-semibold text-text">
                        {formatNumber(ed.total_extension_hours, 1)} h · Média:{" "}
                        {formatNumber(ed.avg_grade, 2)}
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-background">
                      <div
                        className="h-full rounded-full bg-computacao"
                        style={{
                          width: `${Math.min(Math.max(hoursPct, 0), 100)}%`,
                        }}
                      />
                    </div>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
