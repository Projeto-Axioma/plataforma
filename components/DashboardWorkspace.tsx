"use client";

import { useCallback, useEffect, useState } from "react";
import PortalRoleGate from "@/components/PortalRoleGate";
import {
  AttendanceEvolutionPanelView,
  EditionsComparisonPanelView,
  ExtensionHoursPanelView,
  FunnelAndDemographicsPanelView,
  GradeHistogramPanel,
} from "@/components/analytics/AnalyticsVisuals";
import {
  ApiError,
  type CourseModality,
  type DashboardAnalyticsResponse,
  getDashboardAnalytics,
  getInstitutionalReportCsvUrl,
} from "@/lib/api";

function formatMetric(value: number | null, decimals = 1): string {
  if (value === null || Number.isNaN(value)) return "—";
  return value.toFixed(decimals).replace(".", ",");
}

const filterControlClass =
  "w-full rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-2 text-sm text-text focus:border-secondary";

function DashboardContent() {
  const [editionId, setEditionId] = useState<string>("");
  const [modality, setModality] = useState<CourseModality | "">("");
  const [courseId, setCourseId] = useState<string>("");

  const [data, setData] = useState<DashboardAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [downloadingCsv, setDownloadingCsv] = useState(false);

  const fetchAnalytics = useCallback(async () => {
    setErrorMessage(null);
    setLoading(true);
    try {
      const response = await getDashboardAnalytics({
        edition_id: editionId || undefined,
        modality: modality || undefined,
        course_id: courseId || undefined,
      });
      setData(response);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar os indicadores do dashboard.",
      );
    } finally {
      setLoading(false);
    }
  }, [editionId, modality, courseId]);

  useEffect(() => {
    fetchAnalytics();
  }, [fetchAnalytics]);

  const handleExportCsv = async () => {
    if (!data) return;
    setErrorMessage(null);
    setDownloadingCsv(true);
    try {
      const url = getInstitutionalReportCsvUrl({
        edition_id: data.edition.id,
        modality: modality || undefined,
        course_id: courseId || undefined,
      });
      const response = await fetch(url, { credentials: "include" });
      if (!response.ok) {
        throw new Error(`Falha ao exportar relatório (${response.status}).`);
      }
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = `relatorio-axioma-${data.edition.code}.csv`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
    } catch (error) {
      setErrorMessage(
        error instanceof Error
          ? error.message
          : "Não foi possível exportar o relatório CSV.",
      );
    } finally {
      setDownloadingCsv(false);
    }
  };

  return (
    <div className="space-y-8">
      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-5 sm:p-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="grid flex-1 gap-4 sm:grid-cols-3">
            <label className="space-y-1.5">
              <span className="block text-xs font-semibold text-secondary">
                Edição
              </span>
              <select
                value={editionId || data?.edition.id || ""}
                onChange={(event) => {
                  setEditionId(event.target.value);
                  setCourseId("");
                }}
                className={filterControlClass}
              >
                {data?.editions.map((ed) => (
                  <option key={ed.id} value={ed.id}>
                    {ed.code} · {ed.title}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1.5">
              <span className="block text-xs font-semibold text-secondary">
                Modalidade
              </span>
              <select
                value={modality}
                onChange={(event) => {
                  setModality(event.target.value as CourseModality | "");
                  setCourseId("");
                }}
                className={filterControlClass}
              >
                <option value="">Todas as modalidades</option>
                <option value="minicurso">Minicurso</option>
                <option value="extensivo">Curso longo</option>
              </select>
            </label>

            <label className="space-y-1.5">
              <span className="block text-xs font-semibold text-secondary">
                Turma
              </span>
              <select
                value={courseId}
                onChange={(event) => setCourseId(event.target.value)}
                className={filterControlClass}
              >
                <option value="">Todas as turmas</option>
                {data?.courses.map((course) => (
                  <option key={course.id} value={course.id}>
                    {course.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={fetchAnalytics}
              disabled={loading}
              className="rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-display font-medium text-secondary transition-colors hover:border-secondary hover:text-text disabled:opacity-55"
            >
              {loading ? "Atualizando..." : "Atualizar dados"}
            </button>
            <button
              type="button"
              onClick={handleExportCsv}
              disabled={!data || downloadingCsv}
              className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:opacity-55"
            >
              {downloadingCsv ? "Gerando CSV..." : "Exportar CSV institucional"}
            </button>
          </div>
        </div>

        {errorMessage ? (
          <div className="mt-4 rounded-tr-[1rem] border border-fisica/40 bg-fisica/10 px-4 py-3 text-sm text-fisica">
            {errorMessage}
          </div>
        ) : null}
      </section>

      {loading && !data ? (
        <div className="rounded-tr-[2rem] border border-secondary/15 bg-background p-8 text-sm text-secondary">
          Consolidando indicadores da base PostgreSQL...
        </div>
      ) : null}

      {data ? (
        <>
          <section
            aria-label="Indicadores principais da edição"
            className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5"
          >
            <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-background p-5">
              <p className="text-xs font-semibold text-secondary">
                Inscritos / Matriculados
              </p>
              <p className="mt-2 font-display text-2xl font-semibold tabular-nums text-text">
                {data.kpis.total_applicants} / {data.kpis.total_enrolled}
              </p>
              <p className="mt-1 text-xs text-secondary">
                {data.kpis.total_convoked} convocado(s) ·{" "}
                {data.kpis.total_dropouts_explicit} desistência(s)
              </p>
            </div>

            <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-background p-5">
              <p className="text-xs font-semibold text-secondary">
                Frequência média
              </p>
              <p className="mt-2 font-display text-2xl font-semibold tabular-nums text-text">
                {formatMetric(data.kpis.attendance_rate_pct, 1)}%
              </p>
              <p className="mt-1 text-xs text-secondary">
                {data.kpis.eligible_certificate_count} apto(s) ·{" "}
                {data.kpis.dropout_alert_count} em alerta
              </p>
            </div>

            <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-background p-5">
              <p className="text-xs font-semibold text-secondary">
                Média / Mediana notas
              </p>
              <p className="mt-2 font-display text-2xl font-semibold tabular-nums text-text">
                {formatMetric(data.kpis.grade_average, 2)} /{" "}
                {formatMetric(data.kpis.grade_median, 2)}
              </p>
              <p className="mt-1 text-xs text-secondary">
                DP: {formatMetric(data.kpis.grade_stddev, 2)} ·{" "}
                {data.grades.sample_size} avaliado(s)
              </p>
            </div>

            <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-background p-5">
              <p className="text-xs font-semibold text-secondary">
                Horas de extensão
              </p>
              <p className="mt-2 font-display text-2xl font-semibold tabular-nums text-text">
                {formatMetric(data.kpis.total_extension_hours, 1)} h
              </p>
              <p className="mt-1 text-xs text-secondary">
                {data.extension_hours.total_logs} registro(s) na edição
              </p>
            </div>

            <div className="rounded-tr-[1.5rem] border border-secondary/15 bg-background p-5">
              <p className="text-xs font-semibold text-secondary">
                Operação da equipe
              </p>
              <p className="mt-2 font-display text-2xl font-semibold tabular-nums text-text">
                {data.kpis.tasks_completed} /{" "}
                {data.kpis.tasks_open + data.kpis.tasks_completed}
              </p>
              <p className="mt-1 text-xs text-secondary">
                {data.kpis.tasks_open} em aberto · {data.kpis.tasks_overdue} em
                atraso
              </p>
            </div>
          </section>

          <GradeHistogramPanel grades={data.grades} />
          <AttendanceEvolutionPanelView attendance={data.attendance} />
          <FunnelAndDemographicsPanelView funnel={data.funnel} />
          <ExtensionHoursPanelView extensionHours={data.extension_hours} />
          <EditionsComparisonPanelView
            editions={data.editions_comparison}
            currentEditionId={data.edition.id}
          />
        </>
      ) : null}
    </div>
  );
}

export default function DashboardWorkspace() {
  return (
    <PortalRoleGate
      allowedRoles={["ADM", "SUPERVISOR"]}
      loadingLabel="Carregando dashboard consolidado..."
      eyebrow="Fase 3 · Bloco 3B · Indicadores Institucionais"
      title="Dashboard Consolidado"
      subtitle="Análise em tempo real das notas, frequência aos sábados, funil de seleção, horas de extensão e histórico entre edições — sem exposição de dados pessoais dos alunos."
      deniedHeading="Apenas coordenação e supervisão acessam o Dashboard Consolidado"
    >
      {() => <DashboardContent />}
    </PortalRoleGate>
  );
}
