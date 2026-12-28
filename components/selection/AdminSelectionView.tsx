"use client";

import {
  Fragment,
  useCallback,
  useEffect,
  useState,
  type FormEvent,
} from "react";
import ApplicationAnswers from "@/components/selection/ApplicationAnswers";
import ApplicationsSheetsPanel from "@/components/selection/ApplicationsSheetsPanel";
import { EDITION_CONFIG } from "@/config/edition";
import {
  ApiError,
  createAdminQuestion,
  deleteAdminQuestion,
  getExamRequirement,
  listAdminApplications,
  listAdminQuestions,
  revalidatePublicPaths,
  runEditionRanking,
  setSelectionResultsPublished,
  updateAdminApplication,
  updateAdminEdition,
  updateAdminQuestion,
  type AdminExamQuestion,
  type ApplicationStatus,
  type AuthUser,
  type CourseModality,
  type ExamRequirementResponse,
  type RankingRunResponse,
  type SelectionApplicationItem,
  type SelectionCurrentResponse,
} from "@/lib/api";
import {
  registrationPhase,
  type RegistrationPhase,
} from "@/lib/edition-badge";
import {
  APPLICATION_STATUS_META,
  MODALITY_LABELS,
  examRequirementLabel,
} from "@/lib/selection-labels";

interface AdminSelectionViewProps {
  user: AuthUser;
  selection: SelectionCurrentResponse;
  onEditionUpdated: () => void;
}

type AdminTab = "candidatos" | "questoes";

const PHASE_LABELS: Record<RegistrationPhase, string> = {
  aberta: "Abertas",
  em_breve: "Ainda não abertas",
  encerrada: "Encerradas",
};

/** ISO 8601 -> valor de <input type="datetime-local"> no fuso do navegador. */
function toLocalInputValue(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Valor de <input type="datetime-local"> -> ISO 8601 com fuso (UTC), ou null. */
function fromLocalInputValue(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

export default function AdminSelectionView({
  user,
  selection,
  onEditionUpdated,
}: AdminSelectionViewProps) {
  const isAdm = user.role === "ADM";

  const [activeTab, setActiveTab] = useState<AdminTab>("candidatos");
  const [applications, setApplications] = useState<SelectionApplicationItem[]>(
    [],
  );
  const [examRequirement, setExamRequirement] =
    useState<ExamRequirementResponse | null>(null);
  const [questions, setQuestions] = useState<AdminExamQuestion[]>([]);
  const [loading, setLoading] = useState(true);

  const [filterModality, setFilterModality] = useState<CourseModality | "">("");
  const [filterStatus, setFilterStatus] = useState<ApplicationStatus | "">("");
  const [returningOnly, setReturningOnly] = useState(false);

  const [runningRanking, setRunningRanking] = useState(false);
  const [rankingSummary, setRankingSummary] =
    useState<RankingRunResponse | null>(null);
  const [rowCourses, setRowCourses] = useState<Record<string, string>>({});
  const [rowSecondCourses, setRowSecondCourses] = useState<
    Record<string, string>
  >({});
  const [rowStatuses, setRowStatuses] = useState<
    Record<string, ApplicationStatus>
  >({});
  const [expandedId, setExpandedId] = useState<string | null>(null);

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
  const [qPublish, setQPublish] = useState(false);
  const [creatingQuestion, setCreatingQuestion] = useState(false);

  // Rascunho da janela da prova: null = mostrar o valor salvo na edição.
  const [windowStartDraft, setWindowStartDraft] = useState<string | null>(null);
  const [windowEndDraft, setWindowEndDraft] = useState<string | null>(null);
  const [savingWindow, setSavingWindow] = useState(false);
  const [publishingResults, setPublishingResults] = useState(false);
  const windowStartValue =
    windowStartDraft ?? toLocalInputValue(selection.edition.exam_starts_at);
  const windowEndValue =
    windowEndDraft ?? toLocalInputValue(selection.edition.exam_ends_at);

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
      const nextSecondCourses: Record<string, string> = {};
      const nextStatuses: Record<string, ApplicationStatus> = {};
      for (const item of appsResp.items) {
        nextCourses[item.id] =
          item.assigned_course_id ?? item.first_choice_course_id ?? "";
        // Reingressante que pediu dois cursos longos (vagas à parte, seção 3.7):
        // a 2ª opção já vem sugerida como segundo curso.
        nextSecondCourses[item.id] =
          item.assigned_second_course_id ??
          (item.is_returning_student && item.wants_both_courses
            ? (item.second_choice_course_id ?? "")
            : "");
        nextStatuses[item.id] = item.status;
      }
      setRowCourses(nextCourses);
      setRowSecondCourses(nextSecondCourses);
      setRowStatuses(nextStatuses);
      setExamRequirement(await getExamRequirement(selection.edition.id));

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
  }, [filterModality, filterStatus, isAdm, returningOnly, selection.edition.id]);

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
      setFeedback(
        field === "registration_open" && !nextVal
          ? "Inscrições encerradas. A decisão sobre a prova de cada modalidade foi registrada abaixo."
          : "Configuração da edição atualizada.",
      );
      onEditionUpdated();
      await reloadData();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível atualizar a edição.",
      );
    }
  }

  async function handleSaveExamWindow(clear = false) {
    setFeedback(null);
    setErrorMessage(null);
    setSavingWindow(true);
    try {
      await updateAdminEdition(selection.edition.id, {
        exam_starts_at: clear ? null : fromLocalInputValue(windowStartValue),
        exam_ends_at: clear ? null : fromLocalInputValue(windowEndValue),
      });
      setWindowStartDraft(null);
      setWindowEndDraft(null);
      setFeedback(
        clear
          ? "Janela da prova removida: vale só a chave Prova aberta/fechada."
          : "Janela da prova atualizada.",
      );
      onEditionUpdated();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível salvar a janela da prova.",
      );
    } finally {
      setSavingWindow(false);
    }
  }

  async function handleToggleResults() {
    setFeedback(null);
    setErrorMessage(null);
    setPublishingResults(true);
    const next = !selection.edition.results_published;
    try {
      await setSelectionResultsPublished(selection.edition.id, next);
      setFeedback(
        next
          ? "Resultado publicado: os candidatos já veem nota e classificação."
          : "Publicação retirada: nota e classificação voltaram a ficar ocultas.",
      );
      onEditionUpdated();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível alterar a publicação do resultado.",
      );
    } finally {
      setPublishingResults(false);
    }
  }

  async function handleRunRanking() {
    setFeedback(null);
    setErrorMessage(null);
    setRunningRanking(true);
    try {
      const result = await runEditionRanking(selection.edition.id);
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
    const item = applications.find((a) => a.id === appId);
    const chosenSecond =
      item?.modality === "extensivo" ? rowSecondCourses[appId] || null : null;
    try {
      await updateAdminApplication(appId, {
        status: chosenStatus,
        assigned_course_id: chosenCourse,
        assigned_second_course_id: chosenSecond,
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

  async function handleTogglePublishQuestion(question: AdminExamQuestion) {
    setFeedback(null);
    setErrorMessage(null);
    try {
      const updated = await updateAdminQuestion(question.id, {
        is_published: !question.is_published,
      });
      setQuestions((prev) =>
        prev.map((q) => (q.id === updated.id ? updated : q)),
      );
      setFeedback(
        updated.is_published
          ? `Questão ${updated.order_index} publicada na prova.`
          : `Questão ${updated.order_index} voltou a ser rascunho.`,
      );
      await reloadData();
      onEditionUpdated();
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
        is_published: qPublish,
      });
      setQStatement("");
      setQOptions({ A: "", B: "", C: "", D: "", E: "" });
      setFeedback(
        qPublish
          ? "Nova questão adicionada à prova."
          : "Nova questão salva como rascunho. Publique-a para que entre na prova.",
      );
      setQPublish(false);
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
                {
                  PHASE_LABELS[
                    registrationPhase(selection.edition, EDITION_CONFIG)
                  ]
                }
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
              <button
                type="button"
                disabled={publishingResults}
                onClick={handleToggleResults}
                title={
                  selection.edition.exam_open && !selection.edition.results_published
                    ? "Feche a prova antes de publicar o resultado."
                    : undefined
                }
                className="rounded-tr-[0.95rem] border border-white/25 bg-white/10 px-3.5 py-2 text-sm font-semibold text-white transition-colors hover:bg-white/20 disabled:opacity-60"
              >
                Resultado:{" "}
                {selection.edition.results_published
                  ? "Publicado"
                  : "Não publicado"}
              </button>
            </div>
          )}
        </div>

        {isAdm && (
          <div className="mt-5 flex flex-wrap items-end gap-3 border-t border-white/15 pt-4">
            <div>
              <label
                htmlFor="exam-window-start"
                className="block text-sm text-alternative"
              >
                Início da prova
              </label>
              <input
                id="exam-window-start"
                type="datetime-local"
                value={windowStartValue}
                onChange={(event) => setWindowStartDraft(event.target.value)}
                className="mt-1 rounded-tr-[0.95rem] border border-white/25 bg-white/10 px-3 py-1.5 text-sm text-white [color-scheme:dark]"
              />
            </div>
            <div>
              <label
                htmlFor="exam-window-end"
                className="block text-sm text-alternative"
              >
                Fim da prova
              </label>
              <input
                id="exam-window-end"
                type="datetime-local"
                value={windowEndValue}
                onChange={(event) => setWindowEndDraft(event.target.value)}
                className="mt-1 rounded-tr-[0.95rem] border border-white/25 bg-white/10 px-3 py-1.5 text-sm text-white [color-scheme:dark]"
              />
            </div>
            <button
              type="button"
              disabled={savingWindow}
              onClick={() => handleSaveExamWindow(false)}
              className="rounded-tr-[0.95rem] border border-white/25 bg-white/10 px-3.5 py-2 text-sm font-semibold text-white transition-colors hover:bg-white/20 disabled:opacity-60"
            >
              Salvar janela
            </button>
            {(selection.edition.exam_starts_at ||
              selection.edition.exam_ends_at) && (
              <button
                type="button"
                disabled={savingWindow}
                onClick={() => handleSaveExamWindow(true)}
                className="rounded-tr-[0.95rem] border border-white/25 bg-transparent px-3.5 py-2 text-sm font-semibold text-alternative transition-colors hover:bg-white/10 disabled:opacity-60"
              >
                Remover janela
              </button>
            )}
            <p className="w-full text-sm text-alternative">
              Fora da janela ninguém inicia a prova nem salva respostas, e as
              provas em andamento terminam no horário de fim. A chave
              &quot;Prova&quot; continua valendo: fechá-la encerra as provas em
              andamento. Nota e classificação só aparecem aos candidatos depois
              de publicar o resultado.
            </p>
          </div>
        )}

        {isAdm && (
          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 border-t border-white/15 pt-4">
            <p className="max-w-xl text-sm text-alternative">
              Empates na nota são decididos por sorteio auditável (a semente
              fica registrada) e ninguém é convocado acima das vagas. Quem já
              foi convocado mantém a vaga se a classificação for refeita.
            </p>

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

      {examRequirement && (
        <section className="cartao p-5" aria-labelledby="prova-por-modalidade">
          <h3
            id="prova-por-modalidade"
            className="font-display text-lg font-semibold text-secondary"
          >
            Haverá prova? (Regulamento, seção 3.3)
          </h3>
          <p className="mt-1 text-sm text-text">
            {examRequirement.registration_open
              ? "As inscrições estão abertas: a decisão é registrada pelo sistema quando forem encerradas. Abaixo, a conta com as inscrições de agora."
              : "Decisão registrada ao encerrar as inscrições. Na modalidade sem prova, todos os inscritos são convocados diretamente ao executar a classificação."}
          </p>
          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
            {examRequirement.modalities.map((item) => (
              <div key={item.modality} className="cartao-item p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-display font-semibold text-secondary">
                    {MODALITY_LABELS[item.modality]}
                  </p>
                  <span
                    className={`etiqueta ${
                      item.exam_required === null
                        ? "border-primary/35 bg-primary/15 text-secondary"
                        : item.exam_required
                          ? "border-dados/50 bg-dados/15 text-secondary"
                          : "border-computacao/40 bg-computacao/12 text-secondary"
                    }`}
                  >
                    {examRequirementLabel(item.exam_required)}
                  </span>
                </div>
                <p className="mt-2 text-sm text-text">
                  {item.applicants} inscrito(s) sem contar reingressantes ·{" "}
                  {item.vacancies} vaga(s)
                  {item.exam_required === null
                    ? ` · se encerrasse agora: ${
                        item.exam_required_now ? "com prova" : "sem prova"
                      }`
                    : ""}
                </p>
                {item.courses.length > 0 && (
                  <ul className="mt-2 space-y-1 text-sm text-text">
                    {item.courses.map((course) => (
                      <li key={course.course_id}>
                        {course.name}: {course.demand} pedido(s) para{" "}
                        {course.capacity} vaga(s)
                        {course.demand > course.capacity ? " (passa das vagas)" : ""}
                      </li>
                    ))}
                  </ul>
                )}
                {item.has_attempts && (
                  <p className="aviso aviso-atencao mt-2">
                    Já há prova iniciada nesta modalidade: a prova continua valendo.
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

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
            espera: <strong>{rankingSummary.lista_espera}</strong> · Vagas
            mantidas: <strong>{rankingSummary.seat_holders_kept}</strong> ·
            Convocados nos dois cursos longos:{" "}
            <strong>{rankingSummary.double_course_allocations}</strong>
            {rankingSummary.attempts_finalized ? (
              <>
                {" "}
                · Provas encerradas por tempo:{" "}
                <strong>{rankingSummary.attempts_finalized}</strong>
              </>
            ) : null}
          </p>
          <p className="mt-1">
            {Object.entries(rankingSummary.exam_required)
              .map(
                ([mod, required]) =>
                  `${MODALITY_LABELS[mod as CourseModality] ?? mod}: ${
                    required ? "com prova" : "sem prova (convocação direta)"
                  }`,
              )
              .join(" · ")}
          </p>
          {Object.keys(rankingSummary.tiebreak_seeds).length > 0 && (
            <p className="mt-1 break-all text-sm text-text">
              Sementes do sorteio:{" "}
              {Object.entries(rankingSummary.tiebreak_seeds)
                .map(
                  ([mod, seed]) =>
                    `${MODALITY_LABELS[mod as CourseModality] ?? mod} ${seed}`,
                )
                .join(" · ")}
            </p>
          )}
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

      {isAdm && activeTab === "candidatos" && <ApplicationsSheetsPanel />}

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
                    const isExpanded = expandedId === item.id;
                    return (
                      <Fragment key={item.id}>
                        <tr>
                          <td data-rotulo="Candidato" className="py-3 pr-3">
                            <p className="font-semibold text-secondary">
                              {item.user_name}
                            </p>
                            {"user_email" in item && (
                              <>
                                <p className="text-sm text-text">
                                  {item.user_email}
                                </p>
                                <button
                                  type="button"
                                  aria-expanded={isExpanded}
                                  onClick={() =>
                                    setExpandedId(isExpanded ? null : item.id)
                                  }
                                  className="link-texto min-h-9 text-sm"
                                >
                                  {isExpanded
                                    ? "Ocultar respostas"
                                    : "Ver respostas"}
                                </button>
                              </>
                            )}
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
                            {item.is_returning_student &&
                              item.returning_verified === false && (
                                <span
                                  title="Não há matrícula desta conta em edição anterior. Confira o histórico antes de convocar."
                                  className="ml-2 rounded-full border border-fisica/35 bg-fisica/10 px-2 py-0.5 text-sm font-semibold text-fisica"
                                >
                                  Não verificado
                                </span>
                              )}
                            {item.wants_both_courses && (
                              <span className="etiqueta ml-2 border-computacao/40 bg-computacao/12 text-secondary">
                                Quer cursar as duas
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
                                : (item.modality === "minicurso"
                                      ? selection.edition.minicurso_exam_required
                                      : selection.edition.extensivo_exam_required) ===
                                    false
                                  ? "Sem prova"
                                  : "Pendente"}
                          </td>
                          <td data-rotulo="Turma atribuída" className="py-3 pr-3">
                            {isAdm ? (
                              <div className="flex flex-col gap-1.5">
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
                              {item.modality === "extensivo" && (
                                <select
                                  aria-label={`Segundo curso longo para ${item.user_name}`}
                                  value={rowSecondCourses[item.id] ?? ""}
                                  onChange={(event) =>
                                    setRowSecondCourses((prev) => ({
                                      ...prev,
                                      [item.id]: event.target.value,
                                    }))
                                  }
                                  className="rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-2 py-1 text-sm text-secondary focus:border-secondary"
                                >
                                  <option value="">Sem segundo curso</option>
                                  {matchingCourses
                                    .filter((c) => c.id !== rowCourses[item.id])
                                    .map((c) => (
                                      <option key={c.id} value={c.id}>
                                        2º curso: {c.name}
                                      </option>
                                    ))}
                                </select>
                              )}
                              </div>
                            ) : (
                              <span>
                                {item.assigned_course_name ?? "—"}
                                {item.assigned_second_course_name
                                  ? ` + ${item.assigned_second_course_name}`
                                  : ""}
                              </span>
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
                        {isExpanded && "user_email" in item && (
                          <tr className="tabela-cartoes-detalhe bg-surface/70">
                            <td colSpan={6} className="p-4">
                              <ApplicationAnswers application={item} />
                            </td>
                          </tr>
                        )}
                      </Fragment>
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
                      {!question.is_published && (
                        <span className="rounded-full border border-secondary/25 bg-background px-2.5 py-0.5 text-sm font-semibold text-secondary/75">
                          Rascunho
                        </span>
                      )}
                    </div>

                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleTogglePublishQuestion(question)}
                        className="rounded-tr-[0.95rem] border border-secondary/25 bg-background px-3 py-1.5 text-sm font-semibold text-secondary hover:border-secondary"
                      >
                        {question.is_published
                          ? "Voltar a rascunho"
                          : "Publicar na prova"}
                      </button>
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

            <label className="mt-4 flex cursor-pointer items-center gap-2 text-sm font-semibold text-secondary">
              <input
                type="checkbox"
                checked={qPublish}
                onChange={(event) => setQPublish(event.target.checked)}
                className="h-4 w-4 accent-primary"
              />
              Publicar na prova ao cadastrar (sem marcar, a questão fica como
              rascunho)
            </label>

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
