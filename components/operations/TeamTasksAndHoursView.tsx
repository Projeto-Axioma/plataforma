"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import ExtensionHoursSheetsPanel from "@/components/operations/ExtensionHoursSheetsPanel";
import { safeHttpUrl } from "@/lib/safe-url";
import {
  ApiError,
  createExtensionHour,
  createTeamTask,
  deleteExtensionHour,
  deleteTeamTask,
  getExtensionHoursCsvUrl,
  getExtensionHoursSummary,
  listEditions,
  listExtensionHours,
  listTaskStaffMembers,
  listTeamTasks,
  updateTeamTask,
  type AuthUser,
  type EditionPublic,
  type ExtensionActivityCategory,
  type ExtensionHourPublic,
  type ExtensionHoursSummaryResponse,
  type StaffMemberSummary,
  type TaskCategory,
  type TaskPriority,
  type TaskStatus,
  type TeamTaskPublic,
} from "@/lib/api";

const TASK_CATEGORY_LABELS: Record<TaskCategory, string> = {
  aulas_ementas: "Aulas e ementas",
  avaliacoes: "Avaliações",
  captacao_divulgacao: "Captação e divulgação",
  administrativo_cie: "Administrativo / CIE",
  tech_plataforma: "Tech e plataforma",
  acompanhamento: "Acompanhamento de alunos",
};

const TASK_STATUS_ORDER: TaskStatus[] = [
  "a_fazer",
  "em_andamento",
  "revisao",
  "concluido",
];

const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  a_fazer: "A fazer",
  em_andamento: "Em andamento",
  revisao: "Revisão",
  concluido: "Concluído",
};

const TASK_PRIORITY_LABELS: Record<TaskPriority, string> = {
  alta: "Alta",
  media: "Média",
  baixa: "Baixa",
};

const PRIORITY_BADGE_CLASSES: Record<TaskPriority, string> = {
  alta: "border-fisica/35 bg-fisica/12 text-fisica",
  media: "border-dados/45 bg-dados/18 text-secondary",
  baixa: "border-secondary/25 bg-surface text-secondary",
};

const EXTENSION_CATEGORY_LABELS: Record<ExtensionActivityCategory, string> = {
  aula: "Aula ministrada",
  monitoria: "Monitoria",
  preparacao: "Preparação de material",
  reuniao: "Reunião de equipe",
  administrativo: "Administrativo / CIE",
  divulgacao: "Divulgação e captação",
  tech: "Tecnologia e plataforma",
  acompanhamento: "Acompanhamento de alunos",
};

const TASK_TO_HOUR_CATEGORY: Record<TaskCategory, ExtensionActivityCategory> = {
  aulas_ementas: "preparacao",
  avaliacoes: "preparacao",
  captacao_divulgacao: "divulgacao",
  administrativo_cie: "administrativo",
  tech_plataforma: "tech",
  acompanhamento: "acompanhamento",
};

const DATE_FORMAT = new Intl.DateTimeFormat("pt-BR", {
  timeZone: "UTC",
});

function formatIsoDate(value: string | null): string {
  if (!value) return "Sem prazo";
  return DATE_FORMAT.format(new Date(`${value}T00:00:00Z`));
}

function todayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/** O mesmo limite que a API confere, por pessoa, somando os registros da data. */
const DAILY_HOURS_LIMIT = 12;

function formatHours(value: number): string {
  const rounded = Math.round(value * 100) / 100;
  return `${String(rounded).replace(".", ",")} h`;
}

const inputClass =
  "w-full rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-2 text-sm text-text focus:border-secondary";
const labelClass = "block text-sm font-semibold text-secondary";

interface TaskFormState {
  title: string;
  description: string;
  category: TaskCategory;
  priority: TaskPriority;
  status: TaskStatus;
  due_date: string;
  external_url: string;
  assignee_ids: string[];
}

function emptyTaskForm(defaultAssigneeId?: string): TaskFormState {
  return {
    title: "",
    description: "",
    category: "aulas_ementas",
    priority: "media",
    status: "a_fazer",
    due_date: "",
    external_url: "",
    assignee_ids: defaultAssigneeId ? [defaultAssigneeId] : [],
  };
}

interface TeamTasksAndHoursViewProps {
  currentUser: AuthUser;
}

export default function TeamTasksAndHoursView({
  currentUser,
}: TeamTasksAndHoursViewProps) {
  const readOnly = currentUser.role === "SUPERVISOR";
  const isAdm = currentUser.role === "ADM";

  const [activeTab, setActiveTab] = useState<"tarefas" | "horas">("tarefas");
  const [viewMode, setViewMode] = useState<"kanban" | "lista">("kanban");

  const [editions, setEditions] = useState<EditionPublic[]>([]);
  const [selectedEditionId, setSelectedEditionId] = useState<string>("");
  const [staffMembers, setStaffMembers] = useState<StaffMemberSummary[]>([]);
  const [tasks, setTasks] = useState<TeamTaskPublic[]>([]);
  const [tasksTotal, setTasksTotal] = useState(0);
  const [hoursList, setHoursList] = useState<ExtensionHourPublic[]>([]);
  const [hoursTotal, setHoursTotal] = useState(0);
  const [summary, setSummary] = useState<ExtensionHoursSummaryResponse | null>(
    null,
  );

  const [filterCategory, setFilterCategory] = useState<TaskCategory | "">("");
  const [filterAssigneeId, setFilterAssigneeId] = useState("");
  const [onlyMine, setOnlyMine] = useState(false);

  const [showTaskForm, setShowTaskForm] = useState(false);
  const [editingTaskId, setEditingTaskId] = useState<string | null>(null);
  const [taskForm, setTaskForm] = useState<TaskFormState>(() =>
    emptyTaskForm(currentUser.id),
  );

  const [completeTaskId, setCompleteTaskId] = useState<string | null>(null);
  const [completeHours, setCompleteHours] = useState("1");
  const [completeCategory, setCompleteCategory] =
    useState<ExtensionActivityCategory>("preparacao");
  const [completeDate, setCompleteDate] = useState(todayIso);
  const [completeNotes, setCompleteNotes] = useState("");

  const [hourMemberId, setHourMemberId] = useState(currentUser.id);
  const [hourCategory, setHourCategory] =
    useState<ExtensionActivityCategory>("aula");
  const [hourDate, setHourDate] = useState(todayIso);
  const [hourAmount, setHourAmount] = useState("1.5");
  const [hourTaskId, setHourTaskId] = useState("");
  const [hourNotes, setHourNotes] = useState("");

  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [sheetsRefreshToken, setSheetsRefreshToken] = useState(0);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  // Fica dentro do formulário de horas: no celular, o topo da página está fora da tela.
  const [hoursError, setHoursError] = useState<string | null>(null);

  const refreshData = useCallback(
    async (editionOverride?: string) => {
      const targetEdition =
        editionOverride !== undefined ? editionOverride : selectedEditionId;
      const editionParam =
        targetEdition === "all" || targetEdition === ""
          ? undefined
          : targetEdition;
      const allEditions = targetEdition === "all";

      const [tasksRes, hoursRes, summaryRes] = await Promise.all([
        listTeamTasks({
          edition_id: editionParam,
          category: filterCategory || undefined,
          assignee_id: onlyMine ? undefined : filterAssigneeId || undefined,
          only_mine: onlyMine,
        }),
        listExtensionHours({ edition_id: editionParam }),
        getExtensionHoursSummary({
          edition_id: editionParam,
          all_editions: allEditions,
        }),
      ]);
      setTasks(tasksRes.items);
      setTasksTotal(tasksRes.total);
      setHoursList(hoursRes.items);
      setHoursTotal(hoursRes.total);
      setSummary(summaryRes);
    },
    [selectedEditionId, filterCategory, filterAssigneeId, onlyMine],
  );

  useEffect(() => {
    let active = true;
    async function bootstrap() {
      setLoading(true);
      setErrorMessage(null);
      try {
        const [editionItems, members] = await Promise.all([
          listEditions(),
          listTaskStaffMembers(),
        ]);
        if (!active) return;
        setEditions(editionItems);
        setStaffMembers(members);
        const defaultEdition = editionItems[0]?.id ?? "all";
        setSelectedEditionId(defaultEdition);

        const editionParam =
          defaultEdition === "all" ? undefined : defaultEdition;
        const [tasksRes, hoursRes, summaryRes] = await Promise.all([
          listTeamTasks({ edition_id: editionParam }),
          listExtensionHours({ edition_id: editionParam }),
          getExtensionHoursSummary({
            edition_id: editionParam,
            all_editions: defaultEdition === "all",
          }),
        ]);
        if (!active) return;
        setTasks(tasksRes.items);
        setTasksTotal(tasksRes.total);
        setHoursList(hoursRes.items);
        setHoursTotal(hoursRes.total);
        setSummary(summaryRes);
      } catch (error) {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar tarefas e horas de extensão.",
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    bootstrap();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedEditionId) return;
    refreshData().catch((error) => {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao atualizar tarefas e horas.",
      );
    });
  }, [selectedEditionId, filterCategory, filterAssigneeId, onlyMine, refreshData]);

  useEffect(() => {
    if (!feedback) return;
    const timer = window.setTimeout(() => setFeedback(null), 7000);
    return () => window.clearTimeout(timer);
  }, [feedback]);

  const today = useMemo(() => todayIso(), []);
  const counts = useMemo(() => {
    let open = 0;
    let done = 0;
    let overdue = 0;
    for (const item of tasks) {
      if (item.status === "concluido") {
        done += 1;
      } else {
        open += 1;
        if (item.due_date && item.due_date < today) overdue += 1;
      }
    }
    return { open, done, overdue };
  }, [tasks, today]);

  const selectableStaff = useMemo(() => {
    const keptInactive = new Set(taskForm.assignee_ids);
    return staffMembers.filter(
      (member) => member.is_active || keptInactive.has(member.id),
    );
  }, [staffMembers, taskForm.assignee_ids]);

  const activeStaffOnly = useMemo(
    () => staffMembers.filter((member) => member.is_active),
    [staffMembers],
  );

  function openNewTaskForm() {
    setEditingTaskId(null);
    setTaskForm(emptyTaskForm(readOnly ? undefined : currentUser.id));
    setShowTaskForm(true);
    setErrorMessage(null);
  }

  function openEditTaskForm(task: TeamTaskPublic) {
    setEditingTaskId(task.id);
    setTaskForm({
      title: task.title,
      description: task.description,
      category: task.category,
      priority: task.priority,
      status: task.status,
      due_date: task.due_date ?? "",
      external_url: task.external_url ?? "",
      assignee_ids: task.assignees.map((item) => item.id),
    });
    setShowTaskForm(true);
    setErrorMessage(null);
  }

  function toggleAssignee(userId: string) {
    setTaskForm((prev) => {
      const exists = prev.assignee_ids.includes(userId);
      return {
        ...prev,
        assignee_ids: exists
          ? prev.assignee_ids.filter((id) => id !== userId)
          : [...prev.assignee_ids, userId],
      };
    });
  }

  async function handleSaveTask(event: FormEvent) {
    event.preventDefault();
    if (readOnly) return;
    setErrorMessage(null);
    setFeedback(null);
    setBusyKey("save-task");
    try {
      const editionForCreate =
        selectedEditionId && selectedEditionId !== "all"
          ? selectedEditionId
          : editions[0]?.id ?? null;

      if (editingTaskId) {
        await updateTeamTask(editingTaskId, {
          title: taskForm.title,
          description: taskForm.description,
          category: taskForm.category,
          priority: taskForm.priority,
          status: taskForm.status,
          due_date: taskForm.due_date || null,
          external_url: taskForm.external_url.trim() || null,
          assignee_ids: taskForm.assignee_ids,
        });
        setFeedback("Tarefa atualizada.");
      } else {
        await createTeamTask({
          edition_id: editionForCreate,
          title: taskForm.title,
          description: taskForm.description,
          category: taskForm.category,
          priority: taskForm.priority,
          status: taskForm.status,
          due_date: taskForm.due_date || null,
          external_url: taskForm.external_url.trim() || null,
          assignee_ids: taskForm.assignee_ids,
        });
        setFeedback("Tarefa criada.");
      }
      setShowTaskForm(false);
      setEditingTaskId(null);
      await refreshData();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível salvar a tarefa.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleStatusChange(task: TeamTaskPublic, nextStatus: TaskStatus) {
    if (readOnly || nextStatus === task.status) return;
    setErrorMessage(null);
    setBusyKey(`status:${task.id}`);
    try {
      await updateTeamTask(task.id, { status: nextStatus });
      await refreshData();
      setFeedback(
        `Status de "${task.title}" alterado para ${TASK_STATUS_LABELS[nextStatus]}.`,
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível alterar o status.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleDeleteTask(task: TeamTaskPublic) {
    if (readOnly) return;
    if (
      !window.confirm(
        `Excluir a tarefa "${task.title}"? As horas já registradas serão mantidas no histórico sem vínculo.`,
      )
    ) {
      return;
    }
    setErrorMessage(null);
    setBusyKey(`del-task:${task.id}`);
    try {
      await deleteTeamTask(task.id);
      if (editingTaskId === task.id) setShowTaskForm(false);
      await refreshData();
      setFeedback("Tarefa excluída.");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível excluir a tarefa.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  function openTab(tab: "tarefas" | "horas") {
    setHoursError(null);
    setActiveTab(tab);
  }

  function openCompleteWithHours(task: TeamTaskPublic) {
    setCompleteTaskId(task.id);
    setCompleteCategory(TASK_TO_HOUR_CATEGORY[task.category]);
    setCompleteHours("1");
    setCompleteDate(todayIso());
    setCompleteNotes(task.title);
    setHoursError(null);
  }

  async function handleConfirmCompleteWithHours(
    event: FormEvent,
    task: TeamTaskPublic,
  ) {
    event.preventDefault();
    if (readOnly) return;
    const numericHours = Number(completeHours);
    if (!Number.isFinite(numericHours) || numericHours <= 0) {
      setHoursError("Informe uma quantidade de horas maior que 0.");
      return;
    }
    setHoursError(null);
    setFeedback(null);
    setBusyKey(`complete:${task.id}`);
    try {
      if (task.status !== "concluido") {
        await updateTeamTask(task.id, { status: "concluido" });
      }
      await createExtensionHour({
        edition_id: task.edition_id,
        task_id: task.id,
        category: completeCategory,
        hours: numericHours,
        activity_date: completeDate,
        notes: completeNotes.trim() || task.title,
      });
      setCompleteTaskId(null);
      await refreshData();
      setSheetsRefreshToken((prev) => prev + 1);
      setFeedback(
        `Tarefa concluída e ${formatHours(numericHours)} registradas em seu nome.`,
      );
    } catch (error) {
      await refreshData().catch(() => undefined);
      setHoursError(
        error instanceof ApiError
          ? error.message
          : "Não foi possível concluir e registrar as horas.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleCreateStandaloneHours(event: FormEvent) {
    event.preventDefault();
    if (readOnly) return;
    const numericHours = Number(hourAmount);
    if (!Number.isFinite(numericHours) || numericHours <= 0) {
      setHoursError("Informe uma quantidade de horas maior que 0.");
      return;
    }
    setHoursError(null);
    setFeedback(null);
    setBusyKey("create-hours");
    try {
      const linkedTask = tasks.find((item) => item.id === hourTaskId);
      const editionForHours = linkedTask
        ? linkedTask.edition_id
        : selectedEditionId && selectedEditionId !== "all"
          ? selectedEditionId
          : editions[0]?.id ?? null;

      await createExtensionHour({
        edition_id: editionForHours,
        member_id: isAdm ? hourMemberId : currentUser.id,
        task_id: hourTaskId || null,
        category: hourCategory,
        hours: numericHours,
        activity_date: hourDate,
        notes: hourNotes.trim(),
      });
      setHourNotes("");
      setHourTaskId("");
      await refreshData();
      setSheetsRefreshToken((prev) => prev + 1);
      setFeedback("Horas de extensão registradas.");
    } catch (error) {
      setHoursError(
        error instanceof ApiError
          ? error.message
          : "Não foi possível registrar as horas.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleDeleteHour(entry: ExtensionHourPublic) {
    if (readOnly) return;
    if (!window.confirm("Remover este lançamento de horas de extensão?")) return;
    setErrorMessage(null);
    setBusyKey(`del-hour:${entry.id}`);
    try {
      await deleteExtensionHour(entry.id);
      await refreshData();
      setSheetsRefreshToken((prev) => prev + 1);
      setFeedback("Lançamento de horas removido.");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível excluir o registro de horas.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  const csvUrl = useMemo(() => {
    const isAll = selectedEditionId === "all";
    return getExtensionHoursCsvUrl({
      edition_id: isAll || !selectedEditionId ? undefined : selectedEditionId,
      all_editions: isAll,
    });
  }, [selectedEditionId]);

  const allEditions = selectedEditionId === "all";
  const activeEdition = useMemo(
    () =>
      allEditions
        ? null
        : editions.find((item) => item.id === selectedEditionId) ?? null,
    [allEditions, editions, selectedEditionId],
  );

  if (loading) {
    return (
      <p className="text-sm text-secondary">
        Carregando quadro operacional e horas de extensão...
      </p>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-tr-[2rem] bg-secondary p-6 text-white">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl">
            <h2 className="font-display text-2xl font-semibold text-white">
              Quadro de demandas e horas acumuladas
            </h2>
            <p className="mt-1 text-sm font-medium text-alternative">
              Operação interna, presença da equipe e extensão
            </p>
            {readOnly && (
              <p className="mt-2 inline-flex rounded-tr-[0.95rem] border border-white/30 bg-white/10 px-3 py-1 text-sm font-medium text-white">
                Modo somente leitura (Supervisão): consulte prazos e exporte relatórios.
              </p>
            )}
          </div>

          <div className="flex max-w-full flex-wrap items-end gap-3">
            <label className="max-w-full space-y-1">
              <span className="block text-sm font-medium text-alternative">
                Ciclo / Edição
              </span>
              <select
                value={selectedEditionId}
                onChange={(event) => setSelectedEditionId(event.target.value)}
                className="max-w-full rounded-tr-[0.95rem] border-2 border-white/30 bg-surface px-3 py-2 text-sm font-semibold text-text focus:border-secondary"
              >
                {editions.map((ed) => (
                  <option key={ed.id} value={ed.id}>
                    {ed.code} — {ed.title}
                  </option>
                ))}
                <option value="all">Todas as edições</option>
              </select>
            </label>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-tr-[1.25rem] border border-white/20 bg-white/10 p-3.5">
            <p className="text-sm text-alternative">Abertas</p>
            <p className="mt-1 font-display text-2xl font-semibold text-white">
              {counts.open}
            </p>
          </div>
          <div className="rounded-tr-[1.25rem] border border-white/20 bg-white/10 p-3.5">
            <p className="text-sm text-alternative">Atrasadas</p>
            <p className="mt-1 font-display text-2xl font-semibold text-white">
              {counts.overdue}
            </p>
          </div>
          <div className="rounded-tr-[1.25rem] border border-white/20 bg-white/10 p-3.5">
            <p className="text-sm text-alternative">Concluídas</p>
            <p className="mt-1 font-display text-2xl font-semibold text-white">
              {counts.done}
            </p>
          </div>
          <div className="rounded-tr-[1.25rem] border border-white/20 bg-white/10 p-3.5">
            <p className="text-sm text-alternative">Horas registradas</p>
            <p className="mt-1 font-display text-2xl font-semibold text-white">
              {formatHours(summary?.total_hours ?? 0)}
            </p>
          </div>
        </div>

        <div
          role="tablist"
          aria-label="Seções do módulo operacional"
          className="mt-6 flex flex-wrap gap-2 border-t border-white/20 pt-4"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "tarefas"}
            onClick={() => openTab("tarefas")}
            className={`rounded-tl-[0.95rem] px-4 py-2 text-sm font-display font-medium transition-colors ${
              activeTab === "tarefas"
                ? "bg-surface text-secondary"
                : "border border-white/40 text-white hover:border-white"
            }`}
          >
            Quadro de Tarefas ({tasks.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "horas"}
            onClick={() => openTab("horas")}
            className={`rounded-tl-[0.95rem] px-4 py-2 text-sm font-display font-medium transition-colors ${
              activeTab === "horas"
                ? "bg-surface text-secondary"
                : "border border-white/40 text-white hover:border-white"
            }`}
          >
            Horas de Extensão &amp; Relatório ({summary?.entries_count ?? 0})
          </button>
        </div>
      </section>

      {feedback && (
        <div
          role="status"
          className="flex items-start justify-between gap-3 rounded-tr-[1.25rem] border border-computacao/45 bg-computacao/15 px-4 py-3 text-sm font-medium text-secondary"
        >
          <span>{feedback}</span>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="shrink-0 text-sm font-semibold text-secondary/75 hover:text-text"
          >
            Fechar
          </button>
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-tr-[1.25rem] border border-fisica/40 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          <span>{errorMessage}</span>
          <button
            type="button"
            onClick={() => setErrorMessage(null)}
            className="shrink-0 text-sm font-semibold text-fisica hover:underline"
          >
            Fechar
          </button>
        </div>
      )}

      {activeTab === "tarefas" ? (
        <div className="space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-4 rounded-tr-[2rem] border border-secondary/15 bg-background p-5">
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1">
                <span className={labelClass}>Visualização</span>
                <div className="inline-flex gap-1.5">
                  <button
                    type="button"
                    aria-pressed={viewMode === "kanban"}
                    onClick={() => setViewMode("kanban")}
                    className={`font-display rounded-tr-[0.95rem] border px-3 py-2 text-sm font-medium transition-colors ${
                      viewMode === "kanban"
                        ? "border-secondary bg-secondary text-white"
                        : "border-secondary/20 bg-surface text-secondary hover:border-secondary"
                    }`}
                  >
                    Kanban
                  </button>
                  <button
                    type="button"
                    aria-pressed={viewMode === "lista"}
                    onClick={() => setViewMode("lista")}
                    className={`font-display rounded-tr-[0.95rem] border px-3 py-2 text-sm font-medium transition-colors ${
                      viewMode === "lista"
                        ? "border-secondary bg-secondary text-white"
                        : "border-secondary/20 bg-surface text-secondary hover:border-secondary"
                    }`}
                  >
                    Lista
                  </button>
                </div>
              </div>

              <label className="space-y-1">
                <span className={labelClass}>Categoria</span>
                <select
                  value={filterCategory}
                  onChange={(event) =>
                    setFilterCategory(event.target.value as TaskCategory | "")
                  }
                  className={inputClass}
                >
                  <option value="">Todas</option>
                  {(Object.keys(TASK_CATEGORY_LABELS) as TaskCategory[]).map(
                    (cat) => (
                      <option key={cat} value={cat}>
                        {TASK_CATEGORY_LABELS[cat]}
                      </option>
                    ),
                  )}
                </select>
              </label>

              <label className="space-y-1">
                <span className={labelClass}>Responsável</span>
                <select
                  value={onlyMine ? "" : filterAssigneeId}
                  disabled={onlyMine}
                  onChange={(event) => setFilterAssigneeId(event.target.value)}
                  className={`${inputClass} disabled:opacity-55`}
                >
                  <option value="">Toda a equipe</option>
                  {staffMembers.map((member) => (
                    <option key={member.id} value={member.id}>
                      {member.full_name}
                      {member.is_active ? "" : " (inativo)"}
                    </option>
                  ))}
                </select>
              </label>

              <label className="inline-flex cursor-pointer items-center gap-2 py-2 text-sm font-medium text-secondary">
                <input
                  type="checkbox"
                  checked={onlyMine}
                  onChange={(event) => setOnlyMine(event.target.checked)}
                />
                <span>Só minhas tarefas</span>
              </label>
            </div>

            {!readOnly && (
              <button
                type="button"
                onClick={openNewTaskForm}
                className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text"
              >
                + Nova tarefa
              </button>
            )}
          </div>

          {showTaskForm && !readOnly && (
            <form
              onSubmit={handleSaveTask}
              className="space-y-4 rounded-tr-[2rem] border border-secondary/20 bg-background p-6"
            >
              <div className="flex items-center justify-between gap-4 border-b border-secondary/15 pb-3">
                <h3 className="font-display text-lg font-semibold text-text">
                  {editingTaskId ? "Editar tarefa" : "Nova tarefa da equipe"}
                </h3>
                <button
                  type="button"
                  onClick={() => {
                    setShowTaskForm(false);
                    setEditingTaskId(null);
                  }}
                  className="text-sm font-semibold text-secondary hover:text-text"
                >
                  Cancelar
                </button>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <label className="space-y-1 sm:col-span-2">
                  <span className={labelClass}>Título *</span>
                  <input
                    type="text"
                    required
                    minLength={2}
                    maxLength={180}
                    value={taskForm.title}
                    onChange={(event) =>
                      setTaskForm({ ...taskForm, title: event.target.value })
                    }
                    placeholder="Ex.: Revisar lista 2 de Álgebra"
                    className={inputClass}
                  />
                </label>

                <label className="space-y-1">
                  <span className={labelClass}>Categoria *</span>
                  <select
                    value={taskForm.category}
                    onChange={(event) =>
                      setTaskForm({
                        ...taskForm,
                        category: event.target.value as TaskCategory,
                      })
                    }
                    className={inputClass}
                  >
                    {(Object.keys(TASK_CATEGORY_LABELS) as TaskCategory[]).map(
                      (cat) => (
                        <option key={cat} value={cat}>
                          {TASK_CATEGORY_LABELS[cat]}
                        </option>
                      ),
                    )}
                  </select>
                </label>

                <label className="space-y-1">
                  <span className={labelClass}>Prioridade</span>
                  <select
                    value={taskForm.priority}
                    onChange={(event) =>
                      setTaskForm({
                        ...taskForm,
                        priority: event.target.value as TaskPriority,
                      })
                    }
                    className={inputClass}
                  >
                    {(Object.keys(TASK_PRIORITY_LABELS) as TaskPriority[]).map(
                      (prio) => (
                        <option key={prio} value={prio}>
                          {TASK_PRIORITY_LABELS[prio]}
                        </option>
                      ),
                    )}
                  </select>
                </label>

                <label className="space-y-1">
                  <span className={labelClass}>Status</span>
                  <select
                    value={taskForm.status}
                    onChange={(event) =>
                      setTaskForm({
                        ...taskForm,
                        status: event.target.value as TaskStatus,
                      })
                    }
                    className={inputClass}
                  >
                    {TASK_STATUS_ORDER.map((st) => (
                      <option key={st} value={st}>
                        {TASK_STATUS_LABELS[st]}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1">
                  <span className={labelClass}>Prazo</span>
                  <input
                    type="date"
                    value={taskForm.due_date}
                    onChange={(event) =>
                      setTaskForm({ ...taskForm, due_date: event.target.value })
                    }
                    className={inputClass}
                  />
                </label>

                <label className="space-y-1 sm:col-span-2">
                  <span className={labelClass}>
                    Link externo (Drive / GitHub, opcional)
                  </span>
                  <input
                    type="url"
                    value={taskForm.external_url}
                    onChange={(event) =>
                      setTaskForm({
                        ...taskForm,
                        external_url: event.target.value,
                      })
                    }
                    placeholder="https://"
                    className={inputClass}
                  />
                </label>

                <label className="space-y-1 sm:col-span-2 lg:col-span-4">
                  <span className={labelClass}>Descrição / observações</span>
                  <textarea
                    rows={3}
                    maxLength={4000}
                    value={taskForm.description}
                    onChange={(event) =>
                      setTaskForm({
                        ...taskForm,
                        description: event.target.value,
                      })
                    }
                    className={inputClass}
                  />
                </label>
              </div>

              <div className="space-y-2">
                <span className={labelClass}>Responsáveis</span>
                <div className="flex flex-wrap gap-2">
                  {selectableStaff.map((member) => {
                    const selected = taskForm.assignee_ids.includes(member.id);
                    return (
                      <button
                        key={member.id}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => toggleAssignee(member.id)}
                        className={`font-display rounded-tr-[0.95rem] border px-3 py-1.5 text-sm font-medium transition-colors ${
                          selected
                            ? "border-secondary bg-secondary text-white"
                            : "border-secondary/25 bg-surface text-secondary hover:border-secondary"
                        }`}
                      >
                        {member.full_name}
                        {member.is_active ? "" : " (inativo)"}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-2">
                <button
                  type="submit"
                  disabled={busyKey !== null}
                  className="rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:opacity-55"
                >
                  {busyKey === "save-task"
                    ? "Salvando..."
                    : editingTaskId
                      ? "Salvar alterações"
                      : "Criar tarefa"}
                </button>
              </div>
            </form>
          )}

          {tasksTotal > tasks.length && (
            <p
              role="status"
              className="rounded-tr-[1.25rem] border border-dados/45 bg-dados/12 px-4 py-2.5 text-sm text-secondary"
            >
              Exibindo {tasks.length} de {tasksTotal} tarefas. Use os filtros ou
              selecione uma edição específica para ver menos itens.
            </p>
          )}

          {tasks.length === 0 ? (
            <p className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 text-sm text-text/75">
              Nenhuma tarefa encontrada para os filtros atuais.
            </p>
          ) : viewMode === "kanban" ? (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              {TASK_STATUS_ORDER.map((columnStatus) => {
                const columnTasks = tasks.filter(
                  (item) => item.status === columnStatus,
                );
                return (
                  <section
                    key={columnStatus}
                    aria-label={TASK_STATUS_LABELS[columnStatus]}
                    className="flex flex-col rounded-tr-[2rem] border border-secondary/15 bg-background p-4"
                  >
                    <div className="flex items-center justify-between border-b border-secondary/15 pb-3">
                      <h3 className="font-display text-base font-semibold text-text">
                        {TASK_STATUS_LABELS[columnStatus]}
                      </h3>
                      <span className="rounded-tr-[0.65rem] bg-surface px-2.5 py-0.5 text-sm font-semibold text-secondary">
                        {columnTasks.length}
                      </span>
                    </div>
                    <div className="mt-3 space-y-3">
                      {columnTasks.length === 0 ? (
                        <p className="py-4 text-center text-sm text-text/70">
                          Sem tarefas nesta coluna.
                        </p>
                      ) : (
                        columnTasks.map((task) => (
                          <TaskCard
                            key={task.id}
                            task={task}
                            today={today}
                            readOnly={readOnly}
                            canDelete={
                              isAdm || task.created_by_id === currentUser.id
                            }
                            busyKey={busyKey}
                            isCompleteOpen={completeTaskId === task.id}
                            completeHours={completeHours}
                            completeCategory={completeCategory}
                            completeDate={completeDate}
                            completeNotes={completeNotes}
                            completeError={hoursError}
                            onStatusChange={handleStatusChange}
                            onEdit={openEditTaskForm}
                            onDelete={handleDeleteTask}
                            onOpenComplete={openCompleteWithHours}
                            onCancelComplete={() => setCompleteTaskId(null)}
                            onChangeCompleteHours={setCompleteHours}
                            onChangeCompleteCategory={setCompleteCategory}
                            onChangeCompleteDate={setCompleteDate}
                            onChangeCompleteNotes={setCompleteNotes}
                            onSubmitComplete={handleConfirmCompleteWithHours}
                          />
                        ))
                      )}
                    </div>
                  </section>
                );
              })}
            </div>
          ) : (
            <div className="space-y-3">
              {tasks.map((task) => (
                <TaskCard
                  key={task.id}
                  task={task}
                  today={today}
                  readOnly={readOnly}
                  canDelete={isAdm || task.created_by_id === currentUser.id}
                  busyKey={busyKey}
                  isCompleteOpen={completeTaskId === task.id}
                  completeHours={completeHours}
                  completeCategory={completeCategory}
                  completeDate={completeDate}
                  completeNotes={completeNotes}
                  completeError={hoursError}
                  onStatusChange={handleStatusChange}
                  onEdit={openEditTaskForm}
                  onDelete={handleDeleteTask}
                  onOpenComplete={openCompleteWithHours}
                  onCancelComplete={() => setCompleteTaskId(null)}
                  onChangeCompleteHours={setCompleteHours}
                  onChangeCompleteCategory={setCompleteCategory}
                  onChangeCompleteDate={setCompleteDate}
                  onChangeCompleteNotes={setCompleteNotes}
                  onSubmitComplete={handleConfirmCompleteWithHours}
                />
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-6">
          {!readOnly && (
            <form
              onSubmit={handleCreateStandaloneHours}
              className="space-y-4 rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
            >
              <div className="border-b border-secondary/15 pb-3">
                <h3 className="font-display text-lg font-semibold text-text">
                  Registrar horas de extensão
                </h3>
                <p className="mt-1 text-sm text-text/75">
                  Lance aulas, monitorias, reuniões ou preparação de material
                  com vínculo opcional a uma tarefa. São no máximo{" "}
                  {DAILY_HOURS_LIMIT} horas por pessoa por dia, somando tudo o
                  que está registrado na data.
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                {isAdm ? (
                  <label className="space-y-1">
                    <span className={labelClass}>Integrante *</span>
                    <select
                      value={hourMemberId}
                      onChange={(event) => setHourMemberId(event.target.value)}
                      className={inputClass}
                    >
                      {activeStaffOnly.map((member) => (
                        <option key={member.id} value={member.id}>
                          {member.full_name} ({member.role})
                        </option>
                      ))}
                    </select>
                  </label>
                ) : (
                  <div className="space-y-1">
                    <span className={labelClass}>Integrante</span>
                    <p className="rounded-tr-[0.95rem] border border-secondary/15 bg-surface px-3 py-2 text-sm text-text">
                      {currentUser.full_name}
                    </p>
                  </div>
                )}

                <label className="space-y-1">
                  <span className={labelClass}>Categoria *</span>
                  <select
                    value={hourCategory}
                    onChange={(event) =>
                      setHourCategory(
                        event.target.value as ExtensionActivityCategory,
                      )
                    }
                    className={inputClass}
                  >
                    {(
                      Object.keys(
                        EXTENSION_CATEGORY_LABELS,
                      ) as ExtensionActivityCategory[]
                    ).map((cat) => (
                      <option key={cat} value={cat}>
                        {EXTENSION_CATEGORY_LABELS[cat]}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1">
                  <span className={labelClass}>Data *</span>
                  <input
                    type="date"
                    required
                    value={hourDate}
                    onChange={(event) => setHourDate(event.target.value)}
                    className={inputClass}
                  />
                </label>

                <label className="space-y-1">
                  <span className={labelClass}>Horas (ex.: 1.5) *</span>
                  <input
                    type="number"
                    required
                    step="0.25"
                    min="0.25"
                    max={DAILY_HOURS_LIMIT}
                    value={hourAmount}
                    onChange={(event) => setHourAmount(event.target.value)}
                    className={inputClass}
                  />
                </label>

                <label className="space-y-1">
                  <span className={labelClass}>Tarefa vinculada (opcional)</span>
                  <select
                    value={hourTaskId}
                    onChange={(event) => setHourTaskId(event.target.value)}
                    className={inputClass}
                  >
                    <option value="">Sem vínculo direto</option>
                    {tasks.map((task) => (
                      <option key={task.id} value={task.id}>
                        {task.title}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 sm:col-span-2 lg:col-span-5">
                  <span className={labelClass}>Descrição da atividade</span>
                  <input
                    type="text"
                    maxLength={1500}
                    value={hourNotes}
                    onChange={(event) => setHourNotes(event.target.value)}
                    placeholder="Ex.: Aula presencial de sábado e plantão de dúvidas"
                    className={inputClass}
                  />
                </label>
              </div>

              {hoursError && <HoursError message={hoursError} />}

              <button
                type="submit"
                disabled={busyKey !== null}
                className="rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:opacity-55"
              >
                {busyKey === "create-hours"
                  ? "Registrando..."
                  : "+ Registrar horas"}
              </button>
            </form>
          )}

          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-secondary/15 pb-4">
              <div>
                <h3 className="font-display text-lg font-semibold text-text">
                  {currentUser.role === "MEMBRO"
                    ? "Suas horas de extensão"
                    : "Consolidado para secretaria do IMPA Tech"}
                </h3>
                <p className="mt-0.5 text-sm text-text/75">
                  {summary?.edition_code
                    ? `Edição ${summary.edition_code}`
                    : "Todas as edições"}{" "}
                  &middot;{" "}
                  {currentUser.role === "MEMBRO" ? "Seu total:" : "Total geral:"}{" "}
                  <strong className="text-secondary">
                    {formatHours(summary?.total_hours ?? 0)}
                  </strong>
                </p>
              </div>
              <a
                href={csvUrl}
                download
                className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text"
              >
                Exportar CSV (IMPA Tech)
              </a>
            </div>

            {!summary || summary.by_member.length === 0 ? (
              <p className="mt-4 text-sm text-text/75">
                Nenhuma hora registrada neste recorte ainda.
              </p>
            ) : (
              <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
                <div
                  className="overflow-x-auto"
                  tabIndex={0}
                  role="region"
                  aria-label="Tabela de horas de extensão por integrante"
                >
                  <table className="tabela-cartoes w-full border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-secondary/15 text-sm font-semibold text-secondary">
                        <th className="py-2 pr-4">Integrante</th>
                        <th className="py-2 pr-4">Registros</th>
                        <th className="py-2 pr-4">Total</th>
                        <th className="py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-secondary/10">
                      {summary.by_member.map((item) => (
                        <tr key={item.member_id}>
                          <td data-rotulo="Integrante" className="py-2.5 pr-4">
                            <p className="font-semibold text-text">
                              {item.full_name}
                            </p>
                            <p className="text-sm text-text/70">{item.email}</p>
                          </td>
                          <td
                            data-rotulo="Registros"
                            className="py-2.5 pr-4 text-text/80"
                          >
                            {item.entries_count}
                          </td>
                          <td
                            data-rotulo="Total"
                            className="py-2.5 pr-4 font-semibold text-secondary"
                          >
                            {formatHours(item.total_hours)}
                          </td>
                          <td data-rotulo="Status" className="py-2.5">
                            {item.is_active ? (
                              <span className="rounded-tr-[0.65rem] bg-computacao/15 px-2.5 py-0.5 text-sm font-semibold text-secondary">
                                Ativo
                              </span>
                            ) : (
                              <span className="rounded-tr-[0.65rem] border border-secondary/25 bg-surface px-2.5 py-0.5 text-sm font-semibold text-text/75">
                                Desligado (histórico)
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="space-y-2 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
                  <h4 className="font-display text-sm font-semibold text-text">
                    Por categoria
                  </h4>
                  <ul className="space-y-2 text-sm">
                    {summary.by_category.map((cat) => (
                      <li
                        key={cat.category}
                        className="flex items-center justify-between gap-2 border-b border-secondary/10 pb-1.5 last:border-b-0 last:pb-0"
                      >
                        <span className="text-text/85">
                          {EXTENSION_CATEGORY_LABELS[cat.category]}
                        </span>
                        <span className="font-semibold text-secondary">
                          {formatHours(cat.total_hours)}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </section>

          {activeEdition ? (
            <ExtensionHoursSheetsPanel
              editionId={activeEdition.id}
              editionCode={activeEdition.code}
              isAdm={isAdm}
              readOnly={readOnly}
              refreshToken={sheetsRefreshToken}
            />
          ) : (
            <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-5 text-sm text-text/80">
              Selecione uma edição específica no topo (ex.:{" "}
              <strong className="text-secondary">2027.1</strong>) para vincular
              ou sincronizar a planilha espelho no Google Drive.
            </section>
          )}

          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
            <h3 className="font-display text-lg font-semibold text-text">
              Histórico de lançamentos ({hoursList.length})
            </h3>
            {hoursTotal > hoursList.length && (
              <p
                role="status"
                className="mt-3 rounded-tr-[1.25rem] border border-dados/45 bg-dados/12 px-4 py-2.5 text-sm text-secondary"
              >
                Exibindo {hoursList.length} de {hoursTotal} lançamentos. Use os
                filtros ou selecione uma edição específica para ver menos itens.
              </p>
            )}
            {hoursList.length === 0 ? (
              <p className="mt-3 text-sm text-text/75">
                Nenhum lançamento registrado neste período.
              </p>
            ) : (
              <ul className="mt-4 divide-y divide-secondary/15">
                {hoursList.map((entry) => {
                  const canRemove =
                    !readOnly && (isAdm || entry.member_id === currentUser.id);
                  return (
                    <li
                      key={entry.id}
                      className="flex flex-wrap items-start justify-between gap-3 py-3.5"
                    >
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-text">
                            {entry.member_name}
                          </span>
                          {!entry.member_is_active && (
                            <span className="rounded-tr-[0.65rem] border border-secondary/25 bg-surface px-2 py-0.5 text-sm font-medium text-text/75">
                              Conta inativa
                            </span>
                          )}
                          <span className="rounded-tr-[0.65rem] bg-alternative/60 px-2 py-0.5 text-sm font-semibold text-secondary">
                            {EXTENSION_CATEGORY_LABELS[entry.category]}
                          </span>
                          <span className="text-sm font-medium text-text/75">
                            {formatIsoDate(entry.activity_date)} &middot; Edição{" "}
                            {entry.edition_code}
                          </span>
                        </div>
                        {entry.task_title && (
                          <p className="text-sm font-medium text-secondary">
                            Tarefa vinculada: {entry.task_title}
                          </p>
                        )}
                        {entry.notes && (
                          <p className="text-sm text-text/80">{entry.notes}</p>
                        )}
                      </div>

                      <div className="flex items-center gap-3">
                        <span className="font-display text-base font-semibold text-secondary">
                          {formatHours(entry.hours)}
                        </span>
                        {canRemove && (
                          <button
                            type="button"
                            disabled={busyKey !== null}
                            onClick={() => handleDeleteHour(entry)}
                            className="text-sm font-semibold text-fisica hover:underline disabled:opacity-55"
                          >
                            Excluir
                          </button>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

function bringIntoView(node: HTMLElement | null) {
  node?.scrollIntoView({ block: "nearest" });
}

/** Por que as horas não entraram. A tarefa concluída muda de coluna: a tela a acompanha. */
function HoursError({ message }: { message: string }) {
  return (
    <p ref={bringIntoView} role="alert" className="aviso aviso-erro scroll-my-24">
      {message}
    </p>
  );
}

interface TaskCardProps {
  task: TeamTaskPublic;
  today: string;
  readOnly: boolean;
  canDelete: boolean;
  busyKey: string | null;
  isCompleteOpen: boolean;
  completeHours: string;
  completeCategory: ExtensionActivityCategory;
  completeDate: string;
  completeNotes: string;
  completeError: string | null;
  onStatusChange: (task: TeamTaskPublic, nextStatus: TaskStatus) => void;
  onEdit: (task: TeamTaskPublic) => void;
  onDelete: (task: TeamTaskPublic) => void;
  onOpenComplete: (task: TeamTaskPublic) => void;
  onCancelComplete: () => void;
  onChangeCompleteHours: (val: string) => void;
  onChangeCompleteCategory: (val: ExtensionActivityCategory) => void;
  onChangeCompleteDate: (val: string) => void;
  onChangeCompleteNotes: (val: string) => void;
  onSubmitComplete: (event: FormEvent, task: TeamTaskPublic) => void;
}

function TaskCard({
  task,
  today,
  readOnly,
  canDelete,
  busyKey,
  isCompleteOpen,
  completeHours,
  completeCategory,
  completeDate,
  completeNotes,
  completeError,
  onStatusChange,
  onEdit,
  onDelete,
  onOpenComplete,
  onCancelComplete,
  onChangeCompleteHours,
  onChangeCompleteCategory,
  onChangeCompleteDate,
  onChangeCompleteNotes,
  onSubmitComplete,
}: TaskCardProps) {
  const isOverdue =
    Boolean(task.due_date) &&
    task.status !== "concluido" &&
    (task.due_date as string) < today;

  return (
    <article className="space-y-3 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          <span
            className={`rounded-tr-[0.65rem] border px-2 py-0.5 text-sm font-semibold ${PRIORITY_BADGE_CLASSES[task.priority]}`}
          >
            {TASK_PRIORITY_LABELS[task.priority]}
          </span>
          <span className="rounded-tr-[0.65rem] bg-background px-2 py-0.5 text-sm font-medium text-secondary">
            {TASK_CATEGORY_LABELS[task.category]}
          </span>
          {isOverdue && (
            <span className="rounded-tr-[0.65rem] border border-fisica/40 bg-fisica/12 px-2 py-0.5 text-sm font-semibold text-fisica">
              Atrasada
            </span>
          )}
        </div>
        {task.logged_hours_total > 0 && (
          <span className="text-sm font-semibold text-secondary">
            {formatHours(task.logged_hours_total)} lançadas
          </span>
        )}
      </div>

      <div>
        <h4 className="font-display text-base font-semibold leading-snug text-text">
          {task.title}
        </h4>
        {task.description && (
          <p className="mt-1 whitespace-pre-line text-sm leading-relaxed text-text/80">
            {task.description}
          </p>
        )}
      </div>

      <div className="space-y-1 text-sm text-text/75">
        <p>
          Prazo:{" "}
          <strong className={isOverdue ? "text-fisica" : "text-secondary"}>
            {formatIsoDate(task.due_date)}
          </strong>
        </p>
        {task.assignees.length > 0 ? (
          <p>
            Responsáveis:{" "}
            {task.assignees
              .map((member) =>
                member.is_active
                  ? member.full_name
                  : `${member.full_name} (inativo)`,
              )
              .join(", ")}
          </p>
        ) : (
          <p>Sem responsável definido</p>
        )}
        {safeHttpUrl(task.external_url) && (
          <p>
            <a
              href={safeHttpUrl(task.external_url)}
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-secondary underline decoration-secondary/35 underline-offset-4 hover:text-text"
            >
              Abrir link externo
            </a>
          </p>
        )}
      </div>

      {!readOnly && (
        <div className="space-y-2 border-t border-secondary/15 pt-3">
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label={`Alterar status de ${task.title}`}
              value={task.status}
              disabled={busyKey !== null}
              onChange={(event) =>
                onStatusChange(task, event.target.value as TaskStatus)
              }
              className="rounded-tr-[0.75rem] border-2 border-secondary/45 bg-surface px-2.5 py-1 text-sm font-semibold text-secondary focus:border-secondary"
            >
              {TASK_STATUS_ORDER.map((st) => (
                <option key={st} value={st}>
                  {TASK_STATUS_LABELS[st]}
                </option>
              ))}
            </select>

            {task.status !== "concluido" && (
              <button
                type="button"
                disabled={busyKey !== null}
                onClick={() => onOpenComplete(task)}
                className="font-display rounded-tl-[0.75rem] border border-computacao/60 bg-computacao/20 px-2.5 py-1 text-sm font-medium text-secondary transition-colors hover:bg-computacao/30 disabled:opacity-55"
              >
                Concluir + horas
              </button>
            )}

            <button
              type="button"
              disabled={busyKey !== null}
              onClick={() => onEdit(task)}
              className="text-sm font-semibold text-secondary hover:text-text"
            >
              Editar
            </button>

            {canDelete && (
              <button
                type="button"
                disabled={busyKey !== null}
                onClick={() => onDelete(task)}
                className="text-sm font-semibold text-fisica hover:underline"
              >
                Excluir
              </button>
            )}
          </div>

          {isCompleteOpen && (
            <form
              onSubmit={(event) => onSubmitComplete(event, task)}
              className="space-y-2.5 rounded-tr-[1rem] border border-secondary/20 bg-background p-3"
            >
              <p className="text-sm font-semibold text-secondary">
                Concluir tarefa e lançar horas em seu nome
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                <label className="space-y-1">
                  <span className="block text-sm font-semibold text-secondary">
                    Horas (até {DAILY_HOURS_LIMIT} por dia)
                  </span>
                  <input
                    type="number"
                    step="0.25"
                    min="0.25"
                    max={DAILY_HOURS_LIMIT}
                    required
                    value={completeHours}
                    onChange={(event) =>
                      onChangeCompleteHours(event.target.value)
                    }
                    className={inputClass}
                  />
                </label>
                <label className="space-y-1">
                  <span className="block text-sm font-semibold text-secondary">
                    Data
                  </span>
                  <input
                    type="date"
                    required
                    value={completeDate}
                    onChange={(event) =>
                      onChangeCompleteDate(event.target.value)
                    }
                    className={inputClass}
                  />
                </label>
                <label className="space-y-1 sm:col-span-2">
                  <span className="block text-sm font-semibold text-secondary">
                    Categoria de extensão
                  </span>
                  <select
                    value={completeCategory}
                    onChange={(event) =>
                      onChangeCompleteCategory(
                        event.target.value as ExtensionActivityCategory,
                      )
                    }
                    className={inputClass}
                  >
                    {(
                      Object.keys(
                        EXTENSION_CATEGORY_LABELS,
                      ) as ExtensionActivityCategory[]
                    ).map((cat) => (
                      <option key={cat} value={cat}>
                        {EXTENSION_CATEGORY_LABELS[cat]}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="space-y-1 sm:col-span-2">
                  <span className="block text-sm font-semibold text-secondary">
                    Observação
                  </span>
                  <input
                    type="text"
                    maxLength={1500}
                    value={completeNotes}
                    onChange={(event) =>
                      onChangeCompleteNotes(event.target.value)
                    }
                    className={inputClass}
                  />
                </label>
              </div>
              {completeError && <HoursError message={completeError} />}
              <div className="flex flex-wrap gap-2">
                <button
                  type="submit"
                  disabled={busyKey !== null}
                  className="rounded-tl-[0.75rem] bg-secondary px-3 py-1.5 text-sm font-display font-medium text-white hover:bg-text disabled:opacity-55 transition-colors"
                >
                  {busyKey === `complete:${task.id}`
                    ? "Salvando..."
                    : "Confirmar"}
                </button>
                <button
                  type="button"
                  onClick={onCancelComplete}
                  className="font-display rounded-tr-[0.75rem] border border-secondary/25 bg-surface px-3 py-1.5 text-sm font-medium text-secondary transition-colors"
                >
                  Cancelar
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </article>
  );
}
