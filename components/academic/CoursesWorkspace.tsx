"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import ClassesStartPanel from "@/components/academic/ClassesStartPanel";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import {
  ApiError,
  getCourseRoster,
  getSheetsStatus,
  listAcademicCourses,
  updateCourseConfig,
  type AcademicCourseSummary,
  type AuthUser,
  type CourseRosterResponse,
  type SheetsStatusResponse,
} from "@/lib/api";
import { MODALITY_LABELS } from "@/lib/selection-labels";

function CoursesContent({ user }: { user: AuthUser }) {
  const isSupervisor = user.role === "SUPERVISOR";
  const isAdm = user.role === "ADM";

  const [courses, setCourses] = useState<AcademicCourseSummary[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState<string>("");
  const [roster, setRoster] = useState<CourseRosterResponse | null>(null);
  const [sheetsStatus, setSheetsStatus] = useState<SheetsStatusResponse | null>(
    null,
  );
  const [sheetsIdInput, setSheetsIdInput] = useState("");
  const [sheetsTabInput, setSheetsTabInput] = useState("Axioma");
  const [githubPathInput, setGithubPathInput] = useState("");
  const [savingConfig, setSavingConfig] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadRoster = useCallback(async (courseId: string) => {
    try {
      const data = await getCourseRoster(courseId);
      setRoster(data);
      setSheetsIdInput(data.course.sheets_spreadsheet_id ?? "");
      setSheetsTabInput(data.course.sheets_tab_name ?? "Axioma");
      setGithubPathInput(data.course.github_path ?? "");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar os alunos da turma.",
      );
    }
  }, []);

  useEffect(() => {
    let active = true;

    async function init() {
      try {
        const list = await listAcademicCourses();
        if (!active) return;
        setCourses(list);
        const preferred =
          list.find((c) => c.enrolled_count > 0) ?? list[0] ?? null;
        if (preferred) {
          setSelectedCourseId(preferred.id);
          await loadRoster(preferred.id);
        }
        if (!isSupervisor) {
          const st = await getSheetsStatus();
          if (active) setSheetsStatus(st);
        }
      } catch (error) {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Erro ao carregar as turmas.",
        );
      }
    }

    init();
    return () => {
      active = false;
    };
  }, [isSupervisor, loadRoster]);

  async function handleSelectCourse(courseId: string) {
    setSelectedCourseId(courseId);
    setFeedback(null);
    setErrorMessage(null);
    await loadRoster(courseId);
  }

  async function handleSaveConfig(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Só ADM muda a planilha, a aba e o caminho do GitHub (a API recusa os demais).
    if (!selectedCourseId || !isAdm) return;
    setFeedback(null);
    setErrorMessage(null);
    setSavingConfig(true);
    try {
      const updated = await updateCourseConfig(selectedCourseId, {
        sheets_spreadsheet_id: sheetsIdInput.trim() || null,
        sheets_tab_name: sheetsTabInput.trim() || "Axioma",
        ...(isAdm ? { github_path: githubPathInput.trim() || null } : {}),
      });
      setCourses((prev) =>
        prev.map((c) => (c.id === updated.id ? updated : c)),
      );
      setSheetsIdInput(updated.sheets_spreadsheet_id ?? "");
      setSheetsTabInput(updated.sheets_tab_name ?? "Axioma");
      setFeedback("Configurações da turma atualizadas.");
      await loadRoster(selectedCourseId);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao salvar configurações da turma.",
      );
    } finally {
      setSavingConfig(false);
    }
  }

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          role="status"
          className="rounded-tr-[1.25rem] border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      {isAdm && <ClassesStartPanel />}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {courses.map((course) => {
          const isSelected = course.id === selectedCourseId;
          return (
            <button
              key={course.id}
              type="button"
              onClick={() => handleSelectCourse(course.id)}
              className={`font-display rounded-tr-[2rem] border p-5 text-left transition-colors ${
                isSelected
                  ? "border-primary bg-secondary text-white"
                  : "border-secondary/15 bg-surface text-secondary hover:border-secondary"
              }`}
            >
              <p
                className={`text-sm ${
                  isSelected ? "text-alternative" : "text-secondary"
                }`}
              >
                {MODALITY_LABELS[course.modality]}
              </p>
              <h2 className="mt-1 font-display text-lg font-semibold">
                {course.name}
              </h2>
              <p
                className={`mt-2 text-sm ${
                  isSelected ? "text-white/85" : "text-text/75"
                }`}
              >
                {course.enrolled_count} aluno(s), {course.sessions_count} aula(s)
              </p>
            </button>
          );
        })}
      </div>

      {roster && (
        <div className="space-y-6">
          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-secondary/15 pb-4">
              <div>
                <h2 className="font-display text-2xl font-semibold text-text">
                  {roster.course.name}
                </h2>
                <p className="mt-1 text-sm text-secondary">
                  Turma selecionada
                </p>
                <p className="mt-1 text-sm text-text/70">
                  GitHub (Projeto-Axioma/aulas):{" "}
                  {roster.course.github_path ?? "Não vinculado"}
                </p>
              </div>

              {!isSupervisor && (
                <div className="flex flex-wrap gap-2">
                  <Link
                    href={`/painel/chamada?turma=${roster.course.id}`}
                    className="font-display rounded-tl-[0.95rem] bg-secondary px-3.5 py-2 text-sm font-medium text-white hover:bg-text transition-colors"
                  >
                    Fazer chamada
                  </Link>
                  <Link
                    href="/painel/notas"
                    className="font-display rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3.5 py-2 text-sm font-medium text-secondary hover:border-secondary transition-colors"
                  >
                    Notas & Sheets
                  </Link>
                  <Link
                    href="/painel/materiais"
                    className="font-display rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3.5 py-2 text-sm font-medium text-secondary hover:border-secondary transition-colors"
                  >
                    Materiais
                  </Link>
                </div>
              )}
            </div>

            {roster.students.length === 0 ? (
              <p className="mt-4 rounded-tr-[1.25rem] border border-secondary/10 bg-surface p-5 text-sm text-text/75">
                Ainda não há estudantes com matrícula confirmada nesta turma.
              </p>
            ) : (
              <div
                className="mt-4 overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Tabela de frequência por estudante"
              >
                <table className="tabela-cartoes w-full border-collapse text-left text-sm sm:min-w-[680px]">
                  <thead>
                    <tr className="border-b border-secondary/15 text-secondary/75">
                      <th className="py-3 pr-4">Estudante</th>
                      <th className="py-3 pr-4">Presenças</th>
                      <th className="py-3 pr-4">Frequência</th>
                      <th className="py-3">Alertas</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-secondary/10">
                    {roster.students.map((student) => (
                      <tr key={student.student_user_id}>
                        <td data-rotulo="Estudante" className="py-3 pr-4">
                          <p className="font-semibold text-secondary">
                            {student.full_name}
                          </p>
                          <p className="text-sm text-text/70">
                            {student.email}
                          </p>
                        </td>
                        <td
                          data-rotulo="Presenças"
                          className="py-3 pr-4 tabular-nums text-secondary"
                        >
                          {student.present_count}P · {student.justified_count}J ·{" "}
                          {student.absent_count}F (de {student.total_sessions})
                        </td>
                        <td
                          data-rotulo="Frequência"
                          className="py-3 pr-4 font-semibold tabular-nums text-secondary"
                        >
                          {student.frequency_pct.toFixed(1)}%
                        </td>
                        <td data-rotulo="Alertas" className="py-3">
                          <div className="flex flex-wrap gap-1.5">
                            {student.dropout_alert && (
                              <span className="rounded-tl-[0.6rem] border border-dados bg-dados/25 px-2.5 py-0.5 text-sm font-medium text-secondary">
                                Alerta: 2 faltas seguidas
                              </span>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {!isSupervisor && (
            <form
              onSubmit={handleSaveConfig}
              className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="font-display text-lg font-semibold text-text">
                    Planilha-espelho de {roster.course.name}
                  </h3>
                  <p className="mt-1 text-sm text-secondary">
                    Integração Google Sheets & GitHub
                  </p>
                </div>
                {sheetsStatus && (
                  <span
                    className={`rounded-tl-[0.6rem] border px-3 py-0.5 text-sm font-medium ${
                      sheetsStatus.configured
                        ? "border-computacao/40 bg-computacao/15 text-secondary"
                        : "border-dados/45 bg-dados/15 text-secondary"
                    }`}
                  >
                    {sheetsStatus.configured
                      ? `Service Account ativa (${sheetsStatus.service_account_email})`
                      : "Credencial Sheets pendente na API"}
                  </span>
                )}
              </div>

              <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="sheets-id"
                    className="block text-sm font-semibold text-secondary/80"
                  >
                    ID ou URL da planilha do Google Sheets
                  </label>
                  <input
                    id="sheets-id"
                    type="text"
                    value={sheetsIdInput}
                    onChange={(event) => setSheetsIdInput(event.target.value)}
                    readOnly={!isAdm}
                    placeholder={
                      isAdm
                        ? "Cole a URL completa ou o ID da planilha"
                        : "Nenhuma planilha vinculada"
                    }
                    className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2 text-sm text-text focus:border-secondary"
                  />
                </div>

                <div>
                  <label
                    htmlFor="sheets-tab"
                    className="block text-sm font-semibold text-secondary/80"
                  >
                    Nome da aba na planilha
                  </label>
                  <input
                    id="sheets-tab"
                    type="text"
                    value={sheetsTabInput}
                    onChange={(event) => setSheetsTabInput(event.target.value)}
                    readOnly={!isAdm}
                    placeholder="Axioma"
                    className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2 text-sm text-text focus:border-secondary"
                  />
                </div>

                {isAdm && (
                  <div className="sm:col-span-2">
                    <label
                      htmlFor="github-path"
                      className="block text-sm font-semibold text-secondary/80"
                    >
                      Caminho no repositório `Projeto-Axioma/aulas` (ADM)
                    </label>
                    <input
                      id="github-path"
                      type="text"
                      value={githubPathInput}
                      onChange={(event) =>
                        setGithubPathInput(event.target.value)
                      }
                      placeholder="Ex.: Extensivos/Calculo-com-Probabilidade"
                      className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2 text-sm text-text focus:border-secondary"
                    />
                  </div>
                )}
              </div>

              {isAdm ? (
                <button
                  type="submit"
                  disabled={savingConfig}
                  className="font-display mt-4 rounded-tl-[0.95rem] bg-secondary px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-text disabled:opacity-55"
                >
                  {savingConfig ? "Salvando..." : "Salvar vínculo da turma"}
                </button>
              ) : (
                <p className="mt-4 text-sm text-text/70">
                  Só quem tem perfil ADM altera a planilha e a aba desta
                  turma.
                </p>
              )}
            </form>
          )}
        </div>
      )}
    </div>
  );
}

export default function CoursesWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ADM", "MEMBRO", "SUPERVISOR"]}
      friso={1}
      title="Gestão de Turmas e Frequência"
      subtitle="Acompanhe os alunos matriculados, a frequência, os alertas de evasão e o vínculo com a planilha-espelho no Google Sheets."
    >
      {(user) => <CoursesContent user={user} />}
    </PortalSectionFrame>
  );
}
