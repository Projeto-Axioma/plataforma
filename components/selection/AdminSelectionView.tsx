"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  createAdminQuestion,
  deleteAdminQuestion,
  listAdminApplications,
  listAdminQuestions,
  revalidatePublicPaths,
  runEditionRanking,
  updateAdminApplication,
  updateAdminEdition,
  updateAdminQuestion,
  type AdminApplicationItem,
  type AdminExamQuestion,
  type ApplicationStatus,
  type AuthUser,
  type CourseModality,
  type RankingRunResponse,
  type SelectionCurrentResponse,
} from "@/lib/api";
import {
  APPLICATION_STATUS_META,
  MODALITY_LABELS,
} from "@/lib/selection-labels";

interface AdminSelectionViewProps {
  user: AuthUser;
  selection: SelectionCurrentResponse;
  onEditionUpdated: () => void;
}

type AdminTab = "candidatos" | "questoes";

export default function AdminSelectionView({
  user,
  selection,
  onEditionUpdated,
}: AdminSelectionViewProps) {
  const isAdm = user.role === "ADM";

  const [activeTab, setActiveTab] = useState<AdminTab>("candidatos");
  const [applications, setApplications] = useState<AdminApplicationItem[]>([]);
  const [questions, setQuestions] = useState<AdminExamQuestion[]>([]);
  const [loading, setLoading] = useState(true);

  const [filterModality, setFilterModality] = useState<CourseModality | "">("");
  const [filterStatus, setFilterStatus] = useState<ApplicationStatus | "">("");
  const [returningOnly, setReturningOnly] = useState(false);

  const [includeTies, setIncludeTies] = useState(true);
  const [runningRanking, setRunningRanking] = useState(false);
  const [rankingSummary, setRankingSummary] =
    useState<RankingRunResponse | null>(null);
  const [rowCourses, setRowCourses] = useState<Record<string, string>>({});
  const [rowStatuses, setRowStatuses] = useState<
    Record<string, ApplicationStatus>
  >({});

  const [qOrder, setQOrder] = useState(6);
  const [qPoints, setQPoints] = useState(2);
  const [qStatement, setQStatement] = useState("");
  const [qOptions, setQOptions] = useState<Record<string, string>>({
    A: "",
    B: "",
    C: "",
    D: "",
    E: "",
  });
  const [qCorrect, setQCorrect] = useState<"A" | "B" | "C" | "D" | "E">("A");
  const [creatingQuestion, setCreatingQuestion] = useState(false);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const reloadData = useCallback(async () => {
    setErrorMessage(null);
    try {
      const appsResp = await listAdminApplications({
        modality: filterModality || undefined,
        status: filterStatus || undefined,
        returning_only: returningOnly || undefined,
      });
      setApplications(appsResp.items);
      const nextCourses: Record<string, string> = {};
      const nextStatuses: Record<string, ApplicationStatus> = {};
      for (const item of appsResp.items) {
        nextCourses[item.id] =
          item.assigned_course_id ?? item.first_choice_course_id ?? "";
        nextStatuses[item.id] = item.status;
      }
      setRowCourses(nextCourses);
      setRowStatuses(nextStatuses);

      if (isAdm) {
        const qList = await listAdminQuestions();
        setQuestions(qList);
        setQOrder(
          qList.length > 0
            ? Math.max(...qList.map((q) => q.order_index)) + 1
            : 1,
        );
      }
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar os dados da seleção.",
      );
    } finally {
      setLoading(false);
    }
  }, [filterModality, filterStatus, isAdm, returningOnly]);

  useEffect(() => {
    reloadData();
  }, [reloadData]);

  async function handleToggleFlag(
    field: "registration_open" | "exam_open",
    nextVal: boolean,
  ) {
    setFeedback(null);
    setErrorMessage(null);
    try {
      await updateAdminEdition(selection.edition.id, { [field]: nextVal });
      await revalidatePublicPaths(["/", "/selecao"]);
      setFeedback("Configuração da edição atualizada.");
      onEditionUpdated();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível atualizar a edição.",
      );
    }
  }

  async function handleRunRanking() {
    setFeedback(null);
    setErrorMessage(null);
    setRunningRanking(true);
    try {
      const result = await runEditionRanking(selection.edition.id, includeTies);
      setRankingSummary(result);
      setFeedback("Classificação executada e convocações atualizadas.");
      await reloadData();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao executar o ranqueamento.",
      );
    } finally {
      setRunningRanking(false);
    }
  }

  async function handleSaveApplicationRow(
    appId: string,
    overrideStatus?: ApplicationStatus,
  ) {
    setFeedback(null);
    setErrorMessage(null);
    const chosenStatus = overrideStatus ?? rowStatuses[appId];
    const chosenCourse = rowCourses[appId] || null;
    try {
      await updateAdminApplication(appId, {
        status: chosenStatus,
        assigned_course_id: chosenCourse,
      });
      setFeedback("Situação da inscrição atualizada.");
      await reloadData();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível atualizar a inscrição.",
      );
    }
  }

  async function handleToggleAnnul(question: AdminExamQuestion) {
    setFeedback(null);
    setErrorMessage(null);
    try {
      const updated = await updateAdminQuestion(question.id, {
        is_annulled: !question.is_annulled,
      });
      setQuestions((prev) =>
        prev.map((q) => (q.id === updated.id ? updated : q)),
      );
      setFeedback(
        updated.is_annulled
          ? `Questão ${updated.order_index} anulada (${updated.regraded_attempts} prova(s) recalculada(s)).`
          : `Questão ${updated.order_index} reativada (${updated.regraded_attempts} prova(s) recalculada(s)).`,
      );
      await reloadData();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao atualizar questão.",
      );
    }
  }

  async function handleDeleteQuestion(questionId: string) {
    setFeedback(null);
    setErrorMessage(null);
    try {
      await deleteAdminQuestion(questionId);
      setFeedback("Questão removida do banco.");
      await reloadData();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível remover a questão.",
      );
    }
  }

  async function handleCreateQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFeedback(null);
    setErrorMessage(null);
    setCreatingQuestion(true);
    try {
      await createAdminQuestion({
        order_index: Number(qOrder),
        points: Number(qPoints),
        statement: qStatement,
        options_json: qOptions,
        correct_option: qCorrect,
        is_published: true,
      });
      setQStatement("");
      setQOptions({ A: "", B: "", C: "", D: "", E: "" });
      setFeedback("Nova questão adicionada à prova.");
      await reloadData();
      onEditionUpdated();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao cadastrar questão.",
      );
    } finally {
      setCreatingQuestion(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-tr-[2rem] bg-secondary p-6 text-white">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="font-display text-2xl font-semibold text-white">
              Seleção {selection.edition.code} ({applications.length} inscrições
              listadas)
            </h2>
            <p className="mt-1 text-sm text-alternative">
              {isAdm ? "Coordenação, ADM" : "Supervisão, Leitura"}
            </p>
          </div>

          {isAdm && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() =>
                  handleToggleFlag(
                    "registration_open",
                    !selection.edition.registration_open,
                  )
                }
                className="font-display rounded-tr-[0.95rem] border border-white/25 bg-white/10 px-3.5 py-2 text-sm font-medium text-white transition-colors hover:bg-white/20"
              >
                Inscrições:{" "}
                {selection.edition.registration_open ? "Abertas" : "Encerradas"}
              </button>
              <button
                type="button"
                onClick={() =>
                  handleToggleFlag("exam_open", !selection.edition.exam_open)
                }
                className="font-display rounded-tr-[0.95rem] border border-white/25 bg-white/10 px-3.5 py-2 text-sm font-medium text-white transition-colors hover:bg-white/20"
              >
                Prova: {selection.edition.exam_open ? "Aberta" : "Fechada"}
              </button>
            </div>
          )}
        </div>

        {isAdm && (
          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 border-t border-white/15 pt-4">
            <label className="flex cursor-pointer items-center gap-2 text-sm text-alternative">
              <input
                type="checkbox"
                checked={includeTies}
                onChange={(event) => setIncludeTies(event.target.checked)}
                className="h-4 w-4 accent-primary"
              />
              Incluir empatados na nota de corte (aceitar vaga extra quando
              houver empate)
            </label>

            <button
              type="button"
              disabled={runningRanking}
              onClick={handleRunRanking}
              className="botao botao-claro botao-pequeno disabled:cursor-not-allowed disabled:opacity-60"
            >
              {runningRanking
                ? "Processando..."
                : "Executar classificação e convocar"}
            </button>
          </div>
        )}
      </section>

      {rankingSummary && (
        <section
          role="status"
          className="rounded-tr-[2rem] border border-computacao/40 bg-computacao/12 p-5 text-sm text-secondary"
        >
          <p className="font-display font-semibold">
            Resumo da classificação executada
          </p>
          <p className="mt-1">
            Convocados Minicursos: <strong>{rankingSummary.convocados_minicurso}</strong>{" "}
            · Convocados cursos longos:{" "}
            <strong>{rankingSummary.convocados_extensivo}</strong> · Lista de
            espera: <strong>{rankingSummary.lista_espera}</strong> · Empates
            incluídos: <strong>{rankingSummary.ties_included}</strong>
          </p>
          <div className="mt-2 flex flex-wrap gap-2 text-sm">
            {Object.entries(rankingSummary.course_allocations).map(
              ([slug, count]) => (
                <span
                  key={slug}
                  className="rounded-tr-[0.6rem] border border-secondary/20 bg-background px-2.5 py-1"
                >
                  {slug}: {count}
                </span>
              ),
            )}
          </div>
        </section>
      )}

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

      {isAdm && (
        <div className="flex gap-2 border-b border-secondary/15 pb-3">
          <button
            type="button"
            onClick={() => setActiveTab("candidatos")}
            className={`rounded-tl-[0.95rem] px-4 py-2 text-sm font-display font-medium transition-colors ${
              activeTab === "candidatos"
                ? "bg-secondary text-white"
                : "border border-secondary/20 bg-background text-secondary hover:border-secondary"
            }`}
          >
            Inscritos & Classificação
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("questoes")}
            className={`rounded-tl-[0.95rem] px-4 py-2 text-sm font-display font-medium transition-colors ${
              activeTab === "questoes"
                ? "bg-secondary text-white"
                : "border border-secondary/20 bg-background text-secondary hover:border-secondary"
            }`}
          >
            Banco de Questões ({questions.length})
          </button>
        </div>
      )}

      {activeTab === "candidatos" && (
        <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
          <div className="flex flex-wrap items-center gap-3 pb-4">
            <select
              aria-label="Filtrar por modalidade"
              value={filterModality}
              onChange={(event) =>
                setFilterModality(event.target.value as CourseModality | "")
              }
              className="rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm font-semibold text-secondary focus:border-secondary"
            >
              <option value="">Todas as modalidades</option>
              <option value="extensivo">Cursos longos</option>
              <option value="minicurso">Minicursos</option>
            </select>

            <select
              aria-label="Filtrar por status"
              value={filterStatus}
              onChange={(event) =>
                setFilterStatus(event.target.value as ApplicationStatus | "")
              }
              className="rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm font-semibold text-secondary focus:border-secondary"
            >
              <option value="">Todos os status</option>
              {Object.entries(APPLICATION_STATUS_META).map(([key, meta]) => (
                <option key={key} value={key}>
                  {meta.label}
                </option>
              ))}
            </select>

            <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-secondary">
              <input
                type="checkbox"
                checked={returningOnly}
                onChange={(event) => setReturningOnly(event.target.checked)}
                className="h-4 w-4 accent-primary"
              />
              Somente reingressantes
            </label>
          </div>

          {loading ? (
            <p className="text-sm text-secondary">
              Carregando inscrições...
            </p>
          ) : applications.length === 0 ? (
            <p className="rounded-tr-[1.25rem] border border-secondary/10 bg-surface p-6 text-sm text-text">
              Nenhuma inscrição encontrada para os filtros selecionados.
            </p>
          ) : (
            <div
              className="overflow-x-auto"
              tabIndex={0}
              role="region"
              aria-label="Tabela de candidatos inscritos"
            >
              <table className="tabela-cartoes w-full border-collapse text-left text-sm sm:min-w-[760px]">
                <thead>
                  <tr className="border-b border-secondary/15 text-secondary">
                    <th className="py-3 pr-3">Candidato</th>
                    <th className="py-3 pr-3">Modalidade / Opções</th>
                    <th className="py-3 pr-3">Nota</th>
                    <th className="py-3 pr-3">Turma atribuída</th>
                    <th className="py-3 pr-3">Status</th>
                    {isAdm && <th className="py-3 text-right">Ações</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-secondary/10">
                  {applications.map((item) => {
                    const statusMeta = APPLICATION_STATUS_META[item.status];
                    const matchingCourses = selection.courses.filter(
                      (c) => c.modality === item.modality,
                    );
                    return (
                      <tr key={item.id}>
                        <td data-rotulo="Candidato" className="py-3 pr-3">
                          <p className="font-semibold text-secondary">
                            {item.user_name}
                          </p>
                          <p className="text-sm text-text">
                            {item.user_email}
                          </p>
                        </td>
                        <td data-rotulo="Modalidade / Opções" className="py-3 pr-3">
                          <span className="font-semibold text-secondary">
                            {MODALITY_LABELS[item.modality]}
                          </span>
                          {item.is_returning_student && (
                            <span className="ml-2 rounded-tl-[0.6rem] border border-dados/50 bg-dados/20 px-2 py-0.5 text-sm font-medium text-secondary">
                              Reingresso
                            </span>
                          )}
                          <p className="text-sm text-text">
                            1ª: {item.first_choice_name ?? "Minicursos"}
                            {item.second_choice_name
                              ? ` · 2ª: ${item.second_choice_name}`
                              : ""}
                          </p>
                        </td>
                        <td
                          data-rotulo="Nota"
                          className="py-3 pr-3 font-semibold text-secondary"
                        >
                          {item.is_returning_student
                            ? "Dispensado"
                            : item.exam_score !== null
                              ? `${item.exam_score.toFixed(1)} (${item.ranking_position ?? "—"}º)`
                              : "Pendente"}
                        </td>
                        <td data-rotulo="Turma atribuída" className="py-3 pr-3">
                          {isAdm ? (
                            <select
                              aria-label={`Turma para ${item.user_name}`}
                              value={rowCourses[item.id] ?? ""}
                              onChange={(event) =>
                                setRowCourses((prev) => ({
                                  ...prev,
                                  [item.id]: event.target.value,
                                }))
                              }
                              className="rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-2 py-1 text-sm text-secondary focus:border-secondary"
                            >
                              <option value="">Sem turma</option>
                              {matchingCourses.map((c) => (
                                <option key={c.id} value={c.id}>
                                  {c.name}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <span>{item.assigned_course_name ?? "—"}</span>
                          )}
                        </td>
                        <td data-rotulo="Status" className="py-3 pr-3">
                          <span
                            className={`inline-flex rounded-tl-[0.6rem] border px-2.5 py-0.5 text-sm font-medium ${statusMeta.badgeClass}`}
                          >
                            {statusMeta.label}
                          </span>
                        </td>
                        {isAdm && (
                          <td
                            data-rotulo="Ações"
                            className="tabela-cartoes-acoes py-3 text-right"
                          >
                            <div className="inline-flex items-center gap-1.5">
                              <select
                                aria-label={`Status de ${item.user_name}`}
                                value={rowStatuses[item.id] ?? item.status}
                                onChange={(event) =>
                                  setRowStatuses((prev) => ({
                                    ...prev,
                                    [item.id]: event.target
                                      .value as ApplicationStatus,
                                  }))
                                }
                                className="rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-2 py-1 text-sm text-secondary focus:border-secondary"
                              >
                                {Object.entries(APPLICATION_STATUS_META).map(
                                  ([key, meta]) => (
                                    <option key={key} value={key}>
                                      {meta.label}
                                    </option>
                                  ),
                                )}
                              </select>
                              <button
                                type="button"
                                onClick={() =>
                                  handleSaveApplicationRow(item.id)
                                }
                                className="rounded-tl-[0.95rem] bg-secondary px-2.5 py-1 text-sm font-display font-medium text-white hover:bg-text transition-colors"
                              >
                                Salvar
                              </button>
                            </div>
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {isAdm && activeTab === "questoes" && (
        <div className="space-y-6">
          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
            <h3 className="font-display text-lg font-semibold text-text">
              Questões da prova ({selection.edition.code})
            </h3>
            <div className="mt-4 space-y-4">
              {questions.map((question) => (
                <div
                  key={question.id}
                  className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-secondary">
                        Q{question.order_index} · {question.points.toFixed(1)}{" "}
                        pts
                      </span>
                      <span className="rounded-tl-[0.6rem] border border-secondary/20 bg-surface px-2.5 py-0.5 text-sm font-medium text-secondary">
                        Gabarito: {question.correct_option}
                      </span>
                      {question.is_annulled && (
                        <span className="rounded-tl-[0.6rem] border border-dados/50 bg-dados/20 px-2.5 py-0.5 text-sm font-medium text-secondary">
                          Anulada
                        </span>
                      )}
                    </div>

                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleToggleAnnul(question)}
                        className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-background px-3 py-1.5 text-sm font-medium text-secondary hover:border-secondary transition-colors"
                      >
                        {question.is_annulled
                          ? "Reativar questão"
                          : "Anular questão"}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteQuestion(question.id)}
                        className="font-display rounded-tr-[0.95rem] border border-fisica/35 bg-background px-3 py-1.5 text-sm font-medium text-fisica hover:bg-fisica/10 transition-colors"
                      >
                        Excluir
                      </button>
                    </div>
                  </div>
                  <p className="mt-2 text-sm text-text">{question.statement}</p>
                </div>
              ))}
            </div>
          </section>

          <form
            onSubmit={handleCreateQuestion}
            className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
          >
            <h3 className="font-display text-lg font-semibold text-text">
              Adicionar nova questão objetiva
            </h3>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label
                  htmlFor="q-order"
                  className="block text-sm font-semibold text-secondary"
                >
                  Ordem
                </label>
                <input
                  id="q-order"
                  type="number"
                  min={1}
                  max={200}
                  required
                  value={qOrder}
                  onChange={(event) => setQOrder(Number(event.target.value))}
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                />
              </div>
              <div>
                <label
                  htmlFor="q-points"
                  className="block text-sm font-semibold text-secondary"
                >
                  Pontuação
                </label>
                <input
                  id="q-points"
                  type="number"
                  step="0.5"
                  min={0.5}
                  max={100}
                  required
                  value={qPoints}
                  onChange={(event) => setQPoints(Number(event.target.value))}
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                />
              </div>
              <div>
                <label
                  htmlFor="q-correct"
                  className="block text-sm font-semibold text-secondary"
                >
                  Gabarito
                </label>
                <select
                  id="q-correct"
                  value={qCorrect}
                  onChange={(event) =>
                    setQCorrect(
                      event.target.value as "A" | "B" | "C" | "D" | "E",
                    )
                  }
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                >
                  {(["A", "B", "C", "D", "E"] as const).map((letter) => (
                    <option key={letter} value={letter}>
                      Alternativa {letter}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-4">
              <label
                htmlFor="q-statement"
                className="block text-sm font-semibold text-secondary"
              >
                Enunciado
              </label>
              <textarea
                id="q-statement"
                required
                minLength={5}
                rows={3}
                value={qStatement}
                onChange={(event) => setQStatement(event.target.value)}
                className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
              />
            </div>

            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {(["A", "B", "C", "D", "E"] as const).map((letter) => (
                <div key={letter}>
                  <label
                    htmlFor={`q-opt-${letter}`}
                    className="block text-sm font-semibold text-secondary"
                  >
                    Alternativa {letter}
                  </label>
                  <input
                    id={`q-opt-${letter}`}
                    type="text"
                    required
                    value={qOptions[letter] ?? ""}
                    onChange={(event) =>
                      setQOptions((prev) => ({
                        ...prev,
                        [letter]: event.target.value,
                      }))
                    }
                    className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                  />
                </div>
              ))}
            </div>

            <button
              type="submit"
              disabled={creatingQuestion}
              className="mt-5 rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:opacity-60"
            >
              {creatingQuestion ? "Salvando questão..." : "Cadastrar questão"}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
