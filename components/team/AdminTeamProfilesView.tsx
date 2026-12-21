"use client";

import Image from "next/image";
import { useCallback, useEffect, useMemo, useState } from "react";
import { TEAM_GROUPS } from "@/config/team";
import {
  ApiError,
  applyTeamSubmission,
  createAdminTeamProfile,
  deleteAdminTeamProfile,
  deleteTeamProfilePhoto,
  fetchTeamProfileFormPhotos,
  getAdminTeamProfile,
  getTeamPhotoUrl,
  importTeamFormResponses,
  listAdminTeamProfiles,
  revalidatePublicPaths,
  setTeamProfileVisibility,
  syncTeamProfileAccounts,
  updateAdminTeamProfile,
  uploadTeamProfilePhoto,
  type TeamImportResult,
  type TeamPhotoKind,
  type TeamProfileAdmin,
  type TeamProfileAdminDetail,
  type TeamProfileStatus,
  type TeamProfileUpdateInput,
  type TeamSection,
  type TeamSubmissionAdmin,
} from "@/lib/api";

type StatusFilter = "todos" | TeamProfileStatus;

const STATUS_META: Record<TeamProfileStatus, { label: string; badgeClass: string }> = {
  pendente: {
    label: "Aguardando revisão",
    badgeClass: "border-dados/45 bg-dados/15 text-secondary",
  },
  publicado: {
    label: "Publicado",
    badgeClass: "border-computacao/40 bg-computacao/15 text-secondary",
  },
  oculto: {
    label: "Oculto",
    badgeClass: "border-secondary/25 bg-background text-secondary/80",
  },
};

const FILTERS: { id: StatusFilter; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "pendente", label: "Aguardando revisão" },
  { id: "publicado", label: "Publicados" },
  { id: "oculto", label: "Ocultos" },
];

const SECTION_LABELS = Object.fromEntries(
  TEAM_GROUPS.map((group) => [group.id, group.label]),
) as Record<TeamSection, string>;

const PHOTO_SLOTS: { kind: TeamPhotoKind; label: string; hint: string }[] = [
  {
    kind: "institucional",
    label: "Foto do IMPA Tech",
    hint: "Aparece no cartão da página Equipe.",
  },
  {
    kind: "livre",
    label: "Outra foto",
    hint: "Aparece quando alguém abre a bio.",
  },
];

const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
const MAX_BIO_CHARS = 600;

const FIELD_LABELS: Record<string, string> = {
  display_name: "nome",
  roles: "funções",
  periods: "períodos",
  axioma_bio: "no Axioma",
  current_bio: "hoje",
  portfolio_url: "portfólio",
  foto_institucional: "foto do IMPA Tech",
  foto_livre: "outra foto",
};

const DATE_FORMAT = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

function formatDate(value: string | null): string {
  return value ? DATE_FORMAT.format(new Date(value)) : "—";
}

interface ProfileDraft {
  display_name: string;
  section: TeamSection;
  headline: string;
  roles: string;
  periods: string;
  axioma_bio: string;
  current_bio: string;
  portfolio_url: string;
  display_order: string;
}

function draftFromProfile(profile: TeamProfileAdmin): ProfileDraft {
  return {
    display_name: profile.display_name,
    section: profile.section,
    headline: profile.headline,
    roles: profile.roles.join("\n"),
    periods: profile.periods.join(", "),
    axioma_bio: profile.axioma_bio,
    current_bio: profile.current_bio,
    portfolio_url: profile.portfolio_url ?? "",
    display_order: String(profile.display_order),
  };
}

function splitLines(value: string): string[] {
  return value
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
}

function splitPeriods(value: string): string[] {
  return value
    .split(/[\s,;]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function sameList(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((item, index) => item === b[index]);
}

/** Só os campos que mudaram, para a auditoria registrar o que de fato foi editado. */
function buildPatch(
  profile: TeamProfileAdmin,
  draft: ProfileDraft,
): TeamProfileUpdateInput {
  const patch: TeamProfileUpdateInput = {};
  const name = draft.display_name.trim();
  if (name !== profile.display_name) patch.display_name = name;
  if (draft.section !== profile.section) patch.section = draft.section;
  const headline = draft.headline.trim();
  if (headline !== profile.headline) patch.headline = headline;
  const roles = splitLines(draft.roles);
  if (!sameList(roles, profile.roles)) patch.roles = roles;
  const periods = splitPeriods(draft.periods);
  if (!sameList(periods, profile.periods)) patch.periods = periods;
  const axiomaBio = draft.axioma_bio.trim();
  if (axiomaBio !== profile.axioma_bio) patch.axioma_bio = axiomaBio;
  const currentBio = draft.current_bio.trim();
  if (currentBio !== profile.current_bio) patch.current_bio = currentBio;
  const portfolio = draft.portfolio_url.trim();
  if (portfolio !== (profile.portfolio_url ?? "")) {
    patch.portfolio_url = portfolio || null;
  }
  const order = Number.parseInt(draft.display_order, 10);
  if (Number.isFinite(order) && order !== profile.display_order) {
    patch.display_order = order;
  }
  return patch;
}

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

function describeImport(result: TeamImportResult): string {
  const parts = [
    plural(result.responses_seen, "resposta lida", "respostas lidas"),
    plural(result.created_profiles, "perfil novo", "perfis novos"),
    plural(
      result.pending_updates,
      "atualização para revisar",
      "atualizações para revisar",
    ),
  ];
  if (result.skipped_duplicates > 0) {
    parts.push(
      plural(result.skipped_duplicates, "já importada antes", "já importadas antes"),
    );
  }
  if (result.skipped_without_consent > 0) {
    parts.push(
      plural(
        result.skipped_without_consent,
        "sem autorização, descartada sem guardar dados",
        "sem autorização, descartadas sem guardar dados",
      ),
    );
  }
  return `Importação concluída: ${parts.join(", ")}.`;
}

function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

const inputClass =
  "w-full rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-2 text-sm text-text focus:border-secondary";
const labelClass = "text-sm font-semibold text-secondary";

export default function AdminTeamProfilesView() {
  const [items, setItems] = useState<TeamProfileAdmin[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<StatusFilter>("todos");
  const [detail, setDetail] = useState<TeamProfileAdminDetail | null>(null);
  const [draft, setDraft] = useState<ProfileDraft | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [createName, setCreateName] = useState("");
  const [createSection, setCreateSection] = useState<TeamSection>("professores");
  const [createEmail, setCreateEmail] = useState("");
  const [createConsent, setCreateConsent] = useState(false);

  const loadList = useCallback(async () => {
    try {
      const response = await listAdminTeamProfiles();
      setItems(response.items);
    } catch (error) {
      setErrorMessage(errorText(error, "Não foi possível carregar os perfis."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  // Avisos de sucesso somem sozinhos; os de erro ficam até a pessoa fechar.
  useEffect(() => {
    if (!feedback) return;
    const timer = window.setTimeout(() => setFeedback(null), 8000);
    return () => window.clearTimeout(timer);
  }, [feedback]);

  const counts = useMemo(() => {
    const result: Record<StatusFilter, number> = {
      todos: items.length,
      pendente: 0,
      publicado: 0,
      oculto: 0,
    };
    for (const item of items) result[item.status] += 1;
    return result;
  }, [items]);

  const visibleItems =
    filter === "todos" ? items : items.filter((item) => item.status === filter);

  const patch = detail && draft ? buildPatch(detail, draft) : {};
  const isDirty = Object.keys(patch).length > 0;

  function resetMessages() {
    setFeedback(null);
    setErrorMessage(null);
  }

  function showDetail(profile: TeamProfileAdminDetail) {
    setDetail(profile);
    setDraft(draftFromProfile(profile));
  }

  async function run(key: string, action: () => Promise<void>, fallback: string) {
    resetMessages();
    setBusyKey(key);
    try {
      await action();
    } catch (error) {
      setErrorMessage(errorText(error, fallback));
    } finally {
      setBusyKey(null);
    }
  }

  async function openProfile(profileId: string) {
    if (
      isDirty &&
      !window.confirm("Há alterações não salvas neste perfil. Deseja descartá-las?")
    ) {
      return;
    }
    await run(
      `abrir:${profileId}`,
      async () => showDetail(await getAdminTeamProfile(profileId)),
      "Não foi possível abrir o perfil.",
    );
  }

  async function handleImport() {
    await run(
      "importar",
      async () => {
        const result = await importTeamFormResponses();
        const photoNote =
          result.photo_errors.length > 0
            ? ` Fotos com problema: ${result.photo_errors.join("; ")}.`
            : "";
        await loadList();
        if (detail) showDetail(await getAdminTeamProfile(detail.id));
        setFeedback(describeImport(result) + photoNote);
      },
      "Não foi possível importar as respostas do formulário.",
    );
  }

  async function handleSyncAccounts() {
    await run(
      "sincronizar-contas",
      async () => {
        const res = await syncTeamProfileAccounts();
        setFeedback(
          `Contas sincronizadas: ${res.created_active} ativa(s), ${res.created_inactive} inativa(s), ${res.already_exists} já existia(m)` +
            (res.skipped > 0 ? `, ${res.skipped} ignorada(s).` : "."),
        );
      },
      "Não foi possível sincronizar as contas a partir dos perfis.",
    );
  }

  async function handleSave() {
    if (!detail || !isDirty) return;
    await run(
      "salvar",
      async () => {
        showDetail(await updateAdminTeamProfile(detail.id, patch));
        await loadList();
        await revalidatePublicPaths(["/equipe"]);
        setFeedback("Alterações salvas.");
      },
      "Não foi possível salvar as alterações.",
    );
  }

  async function handleVisibility(action: "publicar" | "ocultar") {
    if (!detail) return;
    if (isDirty) {
      setErrorMessage("Salve ou descarte as alterações antes de publicar ou ocultar.");
      return;
    }
    await run(
      action,
      async () => {
        showDetail(await setTeamProfileVisibility(detail.id, action));
        await loadList();
        await revalidatePublicPaths(["/equipe"]);
        setFeedback(
          action === "publicar"
            ? "Perfil publicado. A página pública Equipe já foi atualizada."
            : "Perfil ocultado da página pública Equipe.",
        );
      },
      "Não foi possível mudar a visibilidade do perfil.",
    );
  }

  async function handleDelete() {
    if (!detail) return;
    const confirmed = window.confirm(
      `Excluir o perfil de ${detail.display_name}, com fotos e envios? Essa ação não pode ser desfeita. Para tirar o perfil do site sem apagar os dados, use "Ocultar do site".`,
    );
    if (!confirmed) return;
    await run(
      "excluir",
      async () => {
        await deleteAdminTeamProfile(detail.id);
        setDetail(null);
        setDraft(null);
        await loadList();
        await revalidatePublicPaths(["/equipe"]);
        setFeedback("Perfil excluído.");
      },
      "Não foi possível excluir o perfil.",
    );
  }

  async function handlePhotoUpload(kind: TeamPhotoKind, file: File | undefined) {
    if (!detail || !file) return;
    if (file.size > MAX_PHOTO_BYTES) {
      setErrorMessage("A foto passa de 5 MB. Use um arquivo menor.");
      return;
    }
    await run(
      `foto:${kind}`,
      async () => {
        showDetail(await uploadTeamProfilePhoto(detail.id, kind, file));
        await loadList();
        await revalidatePublicPaths(["/equipe"]);
        setFeedback("Foto atualizada.");
      },
      "Não foi possível enviar a foto.",
    );
  }

  async function handlePhotoDelete(kind: TeamPhotoKind) {
    if (!detail) return;
    if (!window.confirm("Remover esta foto do perfil?")) return;
    await run(
      `foto:${kind}`,
      async () => {
        showDetail(await deleteTeamProfilePhoto(detail.id, kind));
        await loadList();
        await revalidatePublicPaths(["/equipe"]);
        setFeedback("Foto removida.");
      },
      "Não foi possível remover a foto.",
    );
  }

  async function handleApply(submission: TeamSubmissionAdmin) {
    if (!detail) return;
    if (
      isDirty &&
      !window.confirm(
        "Aplicar o envio descarta as alterações não salvas neste perfil. Continuar?",
      )
    ) {
      return;
    }
    await run(
      `aplicar:${submission.id}`,
      async () => {
        const result = await applyTeamSubmission(submission.id);
        showDetail(await getAdminTeamProfile(detail.id));
        await loadList();
        await revalidatePublicPaths(["/equipe"]);
        const changedLabels = result.changed_fields.map(
          (field) => FIELD_LABELS[field] ?? field,
        );
        const changed =
          changedLabels.length > 0
            ? `Campos atualizados: ${changedLabels.join(", ")}.`
            : "Nenhum campo mudou.";
        const hasPhotoError = result.photo_errors.length > 0;
        const photoNote = hasPhotoError
          ? ` Fotos com problema (envio mantido pendente para nova tentativa): ${result.photo_errors.join("; ")}.`
          : "";
        setFeedback(
          hasPhotoError
            ? `${changed}${photoNote}`
            : `Envio aplicado. ${changed}`,
        );
      },
      "Não foi possível aplicar o envio.",
    );
  }

  async function handleFetchFormPhotos() {
    if (!detail) return;
    await run(
      "buscar-fotos",
      async () => {
        const result = await fetchTeamProfileFormPhotos(detail.id);
        showDetail(await getAdminTeamProfile(detail.id));
        await loadList();
        if (result.changed_fields.length > 0) {
          await revalidatePublicPaths(["/equipe"]);
        }
        const added = result.changed_fields.map((field) => FIELD_LABELS[field] ?? field);
        const errors =
          result.photo_errors.length > 0
            ? ` Não entraram: ${result.photo_errors.join("; ")}.`
            : "";
        setFeedback(
          added.length > 0
            ? `Fotos do formulário adicionadas: ${added.join(", ")}.${errors}`
            : result.photo_errors.length > 0
              ? `Nenhuma foto entrou.${errors}`
              : "Não há foto do formulário para as posições vazias deste perfil.",
        );
      },
      "Não foi possível buscar as fotos no formulário.",
    );
  }

  async function handleCreate() {
    const name = createName.trim();
    if (!name || !createConsent) return;
    await run(
      "criar",
      async () => {
        const created = await createAdminTeamProfile({
          display_name: name,
          section: createSection,
          contact_email: createEmail.trim() || null,
          consent_confirmed: true,
        });
        showDetail(created);
        setShowCreate(false);
        setCreateName("");
        setCreateEmail("");
        setCreateConsent(false);
        await loadList();
        setFeedback("Perfil criado. Complete os textos e as fotos antes de publicar.");
      },
      "Não foi possível criar o perfil.",
    );
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-4 rounded-tr-[2rem] bg-secondary p-6 text-white">
        <div className="max-w-2xl">
          <h2 className="font-display text-2xl font-semibold text-white">
            Perfis do site ({items.length})
          </h2>
          <p className="mt-1 text-sm font-medium text-alternative">
            Página Equipe, ADM
          </p>
          <p className="mt-1 text-sm text-white/90">
            As respostas do formulário entram aqui como perfis aguardando
            revisão. Confira o texto e as fotos antes de publicar. Cada edição
            fica registrada na auditoria.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleImport}
            disabled={busyKey !== null}
            className="rounded-tl-[0.95rem] bg-surface px-4 py-2 text-sm font-display font-medium text-secondary transition-colors hover:bg-alternative disabled:cursor-not-allowed disabled:opacity-60"
          >
            {busyKey === "importar"
              ? "Importando..."
              : "Importar respostas do formulário"}
          </button>
          <button
            type="button"
            onClick={handleSyncAccounts}
            disabled={busyKey !== null}
            className="rounded-tr-[0.95rem] border border-white/50 px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:border-white disabled:cursor-not-allowed disabled:opacity-60"
          >
            {busyKey === "sincronizar-contas"
              ? "Sincronizando..."
              : "Sincronizar contas"}
          </button>
          <button
            type="button"
            onClick={() => setShowCreate((value) => !value)}
            className="rounded-tr-[0.95rem] border border-white/50 px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:border-white"
          >
            {showCreate ? "Fechar cadastro manual" : "Cadastrar manualmente"}
          </button>
        </div>
      </section>

      {/* Avisos fixos no canto da tela: o editor é longo e os botões ficam embaixo. */}
      <div className="pointer-events-none fixed inset-x-4 bottom-4 z-50 space-y-2 sm:left-auto sm:right-6 sm:w-[28rem]">
        {feedback && (
          <div
            role="status"
            className="pointer-events-auto flex items-start justify-between gap-3 rounded-tr-[1.25rem] border border-computacao/40 bg-background px-4 py-3 text-sm font-medium text-secondary"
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
            className="pointer-events-auto flex items-start justify-between gap-3 rounded-tr-[1.25rem] border border-fisica/40 bg-background px-4 py-3 text-sm font-medium text-fisica"
          >
            <span>{errorMessage}</span>
            <button
              type="button"
              onClick={() => setErrorMessage(null)}
              className="shrink-0 text-sm font-semibold text-fisica/85 hover:underline"
            >
              Fechar
            </button>
          </div>
        )}
      </div>

      {showCreate && (
        <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
          <h3 className="font-display text-lg font-semibold text-text">
            Cadastro manual
          </h3>
          <p className="mt-1 text-sm text-text/75">
            Para quem enviou os dados por outro canal. O perfil começa
            aguardando revisão; textos e fotos são preenchidos depois.
          </p>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <label className="space-y-1">
              <span className={labelClass}>Nome para o site</span>
              <input
                type="text"
                value={createName}
                maxLength={120}
                onChange={(event) => setCreateName(event.target.value)}
                className={inputClass}
              />
            </label>
            <label className="space-y-1">
              <span className={labelClass}>Seção</span>
              <select
                value={createSection}
                onChange={(event) =>
                  setCreateSection(event.target.value as TeamSection)
                }
                className={inputClass}
              >
                {TEAM_GROUPS.map((group) => (
                  <option key={group.id} value={group.id}>
                    {group.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className={labelClass}>E-mail de contato (opcional)</span>
              <input
                type="email"
                value={createEmail}
                onChange={(event) => setCreateEmail(event.target.value)}
                className={inputClass}
              />
            </label>
          </div>
          <label className="mt-4 flex items-start gap-2 text-sm text-text/85">
            <input
              type="checkbox"
              checked={createConsent}
              onChange={(event) => setCreateConsent(event.target.checked)}
              className="mt-1"
            />
            <span>
              A pessoa autorizou por escrito a publicação do nome, das fotos e
              dos textos no site.
            </span>
          </label>
          <button
            type="button"
            onClick={handleCreate}
            disabled={!createName.trim() || !createConsent || busyKey !== null}
            className="mt-4 rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busyKey === "criar" ? "Criando..." : "Criar perfil"}
          </button>
        </section>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <section aria-label="Lista de perfis" className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {FILTERS.map((option) => (
              <button
                key={option.id}
                type="button"
                aria-pressed={filter === option.id}
                onClick={() => setFilter(option.id)}
                className={`font-display rounded-tr-[0.95rem] border px-3 py-1.5 text-sm font-medium transition-colors ${
                  filter === option.id
                    ? "border-secondary bg-secondary text-white"
                    : "border-secondary/20 bg-background text-secondary hover:border-secondary"
                }`}
              >
                {option.label} ({counts[option.id]})
              </button>
            ))}
          </div>

          {loading ? (
            <p className="text-sm text-secondary">
              Carregando perfis...
            </p>
          ) : visibleItems.length === 0 ? (
            <p className="rounded-tr-[2rem] border border-secondary/15 bg-background p-5 text-sm text-text/75">
              {items.length === 0
                ? "Nenhum perfil ainda. Importe as respostas do formulário ou faça um cadastro manual."
                : "Nenhum perfil com este status."}
            </p>
          ) : (
            <ul className="space-y-2">
              {visibleItems.map((item) => {
                const meta = STATUS_META[item.status];
                const isOpen = detail?.id === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => openProfile(item.id)}
                      aria-current={isOpen ? "true" : undefined}
                      className={`font-display w-full rounded-tr-[0.95rem] border bg-background p-4 text-left transition-colors ${
                        isOpen
                          ? "border-secondary"
                          : "border-secondary/15 hover:border-secondary/60"
                      }`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <span className="font-display text-base font-semibold text-text">
                          {item.display_name}
                        </span>
                        <span
                          className={`rounded-tl-[0.6rem] border px-2.5 py-0.5 text-sm font-medium ${meta.badgeClass}`}
                        >
                          {meta.label}
                        </span>
                      </div>
                      <p className="mt-1 text-sm text-text/70">
                        {SECTION_LABELS[item.section]} · atualizado em{" "}
                        {formatDate(item.updated_at)}
                      </p>
                      {item.pending_submissions > 0 && (
                        <p className="mt-2 inline-flex rounded-tl-[0.6rem] border border-primary/35 bg-primary/12 px-2.5 py-0.5 text-sm font-medium text-secondary">
                          {item.pending_submissions === 1
                            ? "1 envio novo para revisar"
                            : `${item.pending_submissions} envios novos para revisar`}
                        </p>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section aria-label="Edição do perfil">
          {!detail || !draft ? (
            <p className="rounded-tr-[2rem] border border-dashed border-secondary/25 bg-background p-6 text-sm text-text/70">
              Escolha um perfil na lista para revisar.
            </p>
          ) : (
            <ProfileEditor
              detail={detail}
              draft={draft}
              setDraft={setDraft}
              isDirty={isDirty}
              busyKey={busyKey}
              onSave={handleSave}
              onDiscard={() => setDraft(draftFromProfile(detail))}
              onVisibility={handleVisibility}
              onDelete={handleDelete}
              onPhotoUpload={handlePhotoUpload}
              onPhotoDelete={handlePhotoDelete}
              onFetchFormPhotos={handleFetchFormPhotos}
              onApply={handleApply}
            />
          )}
        </section>
      </div>
    </div>
  );
}

interface ProfileEditorProps {
  detail: TeamProfileAdminDetail;
  draft: ProfileDraft;
  setDraft: (draft: ProfileDraft) => void;
  isDirty: boolean;
  busyKey: string | null;
  onSave: () => void;
  onDiscard: () => void;
  onVisibility: (action: "publicar" | "ocultar") => void;
  onDelete: () => void;
  onPhotoUpload: (kind: TeamPhotoKind, file: File | undefined) => void;
  onPhotoDelete: (kind: TeamPhotoKind) => void;
  onFetchFormPhotos: () => void;
  onApply: (submission: TeamSubmissionAdmin) => void;
}

function ProfileEditor({
  detail,
  draft,
  setDraft,
  isDirty,
  busyKey,
  onSave,
  onDiscard,
  onVisibility,
  onDelete,
  onPhotoUpload,
  onPhotoDelete,
  onFetchFormPhotos,
  onApply,
}: ProfileEditorProps) {
  const meta = STATUS_META[detail.status];
  const busy = busyKey !== null;
  const pendingSubmissions = detail.submissions.filter((item) => !item.applied_at);
  const appliedSubmissions = detail.submissions.filter((item) => item.applied_at);
  const hasPhoto = (kind: TeamPhotoKind) =>
    detail.photos.some((photo) => photo.kind === kind);
  // Fotos que vieram no formulário e não estão no perfil (por exemplo, recusadas na importação).
  const missingFormPhotos = PHOTO_SLOTS.filter(
    (slot) =>
      !hasPhoto(slot.kind) &&
      appliedSubmissions.some((submission) =>
        slot.kind === "institucional"
          ? submission.has_photo_institutional
          : submission.has_photo_casual,
      ),
  );

  function update<K extends keyof ProfileDraft>(key: K, value: ProfileDraft[K]) {
    setDraft({ ...draft, [key]: value });
  }

  return (
    <div className="space-y-5 rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-secondary/15 pb-4">
        <div>
          <h3 className="font-display text-xl font-semibold text-text">
            {detail.display_name}
          </h3>
          <p className="mt-0.5 text-sm text-text/70">
            {detail.contact_email ?? "Sem e-mail de contato"} · identificador:{" "}
            {detail.slug}
          </p>
          <p className="mt-0.5 text-sm text-text/70">
            Autorização: {formatDate(detail.consent_at)} · Publicado em:{" "}
            {formatDate(detail.published_at)}
          </p>
        </div>
        <span
          className={`rounded-tl-[0.6rem] border px-3 py-0.5 text-sm font-medium ${meta.badgeClass}`}
        >
          {meta.label}
        </span>
      </div>

      {pendingSubmissions.length > 0 && (
        <div className="space-y-3 rounded-tr-[1.5rem] border border-primary/35 bg-primary/8 p-4">
          <p className="text-sm font-semibold text-secondary">
            Nova versão enviada pelo formulário
          </p>
          <p className="text-sm text-text/75">
            Compare com o perfil atual. Aplicar copia nome, funções, períodos,
            textos, link e fotos enviadas; a seção não muda.
          </p>
          {pendingSubmissions.map((submission) => (
            <SubmissionCard
              key={submission.id}
              submission={submission}
              profile={detail}
              busy={busy}
              isApplying={busyKey === `aplicar:${submission.id}`}
              onApply={() => onApply(submission)}
            />
          ))}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <label className="space-y-1">
          <span className={labelClass}>Nome para o site</span>
          <input
            type="text"
            value={draft.display_name}
            maxLength={120}
            onChange={(event) => update("display_name", event.target.value)}
            className={inputClass}
          />
        </label>
        <label className="space-y-1">
          <span className={labelClass}>Seção</span>
          <select
            value={draft.section}
            onChange={(event) => update("section", event.target.value as TeamSection)}
            className={inputClass}
          >
            {TEAM_GROUPS.map((group) => (
              <option key={group.id} value={group.id}>
                {group.label}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 sm:col-span-2">
          <span className={labelClass}>Linha do cartão</span>
          <input
            type="text"
            value={draft.headline}
            maxLength={160}
            onChange={(event) => update("headline", event.target.value)}
            placeholder="Ex.: Minicursos · 2025.2 a 2026.2"
            className={inputClass}
          />
          {draft.section === "professores" && (
            <span className="block text-sm text-text/70">
              Para aparecer automaticamente em Cursos longos ou Minicursos em /equipe, cite o nome do curso na linha do cartão ou nas funções (ex.: Álgebra, Análise, Probabilidade e Cálculo).
            </span>
          )}
        </label>
        <label className="space-y-1">
          <span className={labelClass}>Funções (uma por linha)</span>
          <textarea
            value={draft.roles}
            rows={3}
            onChange={(event) => update("roles", event.target.value)}
            className={inputClass}
          />
        </label>
        <label className="space-y-1">
          <span className={labelClass}>Períodos (separados por vírgula)</span>
          <input
            type="text"
            value={draft.periods}
            onChange={(event) => update("periods", event.target.value)}
            placeholder="2025.2, 2026.1"
            className={inputClass}
          />
        </label>
        <label className="space-y-1 sm:col-span-2">
          <span className={labelClass}>
            No Axioma ({draft.axioma_bio.length}/{MAX_BIO_CHARS})
          </span>
          <textarea
            value={draft.axioma_bio}
            rows={4}
            maxLength={MAX_BIO_CHARS}
            onChange={(event) => update("axioma_bio", event.target.value)}
            className={inputClass}
          />
        </label>
        <label className="space-y-1 sm:col-span-2">
          <span className={labelClass}>
            Hoje ({draft.current_bio.length}/{MAX_BIO_CHARS})
          </span>
          <textarea
            value={draft.current_bio}
            rows={3}
            maxLength={MAX_BIO_CHARS}
            onChange={(event) => update("current_bio", event.target.value)}
            className={inputClass}
          />
        </label>
        <label className="space-y-1">
          <span className={labelClass}>Portfólio ou página pessoal</span>
          <input
            type="url"
            value={draft.portfolio_url}
            onChange={(event) => update("portfolio_url", event.target.value)}
            placeholder="https://"
            className={inputClass}
          />
        </label>
        <label className="space-y-1">
          <span className={labelClass}>Ordem na seção (menor aparece antes)</span>
          <input
            type="number"
            min={0}
            max={1000}
            value={draft.display_order}
            onChange={(event) => update("display_order", event.target.value)}
            className={inputClass}
          />
        </label>
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={onSave}
          disabled={!isDirty || busy}
          className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busyKey === "salvar" ? "Salvando..." : "Salvar alterações"}
        </button>
        {isDirty && (
          <button
            type="button"
            onClick={onDiscard}
            disabled={busy}
            className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-medium text-secondary hover:border-secondary transition-colors"
          >
            Descartar alterações
          </button>
        )}
      </div>

      {missingFormPhotos.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-secondary/15 pt-5">
          <p className="max-w-md text-sm text-text/80">
            {missingFormPhotos.length === 1
              ? `A ${missingFormPhotos[0].label.toLowerCase()} enviada pelo formulário não está no perfil.`
              : "As fotos enviadas pelo formulário não estão no perfil."}
          </p>
          <button
            type="button"
            onClick={onFetchFormPhotos}
            disabled={busy}
            className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-medium text-secondary transition-colors hover:border-secondary disabled:cursor-not-allowed disabled:opacity-55"
          >
            {busyKey === "buscar-fotos" ? "Buscando..." : "Buscar no formulário"}
          </button>
        </div>
      )}

      <div className="grid gap-4 border-t border-secondary/15 pt-5 sm:grid-cols-2">
        {PHOTO_SLOTS.map((slot) => {
          const photo = detail.photos.find((item) => item.kind === slot.kind);
          const src = photo ? getTeamPhotoUrl(photo.admin_path) : null;
          const inputId = `foto-${slot.kind}`;
          return (
            <div key={slot.kind} className="space-y-2">
              <p className={labelClass}>{slot.label}</p>
              <p className="text-sm text-text/70">{slot.hint}</p>
              <div className="relative aspect-[4/5] w-full max-w-[12rem] overflow-hidden rounded-tr-[1.25rem] border border-secondary/15 bg-surface">
                {src && photo ? (
                  <Image
                    src={src}
                    alt={`${slot.label} de ${detail.display_name}`}
                    fill
                    unoptimized
                    sizes="12rem"
                    className="object-cover"
                  />
                ) : (
                  <span className="flex h-full items-center justify-center px-3 text-center text-sm text-text/70">
                    {detail.photos.length > 0
                      ? "Sem foto aqui: o site usa a outra foto"
                      : "Sem foto"}
                  </span>
                )}
              </div>
              {photo && (
                <p className="text-sm text-text/70">
                  {photo.width}×{photo.height} · {Math.round(photo.size_bytes / 1024)} KB
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <label
                  htmlFor={inputId}
                  className="cursor-pointer rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-3 py-1.5 text-sm font-semibold text-secondary hover:border-secondary focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-primary"
                >
                  <span>
                    {busyKey === `foto:${slot.kind}`
                      ? "Enviando..."
                      : photo
                        ? "Trocar foto"
                        : "Enviar foto"}
                  </span>
                  <input
                    id={inputId}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="sr-only"
                    disabled={busy}
                    onChange={(event) => {
                      onPhotoUpload(slot.kind, event.target.files?.[0]);
                      event.target.value = "";
                    }}
                  />
                </label>
                {photo && (
                  <button
                    type="button"
                    onClick={() => onPhotoDelete(slot.kind)}
                    disabled={busy}
                    className="rounded-tr-[0.95rem] px-3 py-1.5 text-sm font-semibold text-fisica hover:underline"
                  >
                    Remover
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-secondary/15 pt-5">
        <div className="flex flex-wrap gap-2">
          {detail.status !== "publicado" && (
            <button
              type="button"
              onClick={() => onVisibility("publicar")}
              disabled={busy}
              className="rounded-tl-[0.95rem] border border-computacao/60 bg-computacao/20 px-4 py-2 text-sm font-display font-medium text-secondary transition-colors hover:bg-computacao/30 disabled:cursor-not-allowed disabled:opacity-55"
            >
              {busyKey === "publicar" ? "Publicando..." : "Publicar no site"}
            </button>
          )}
          {detail.status === "publicado" && (
            <button
              type="button"
              onClick={() => onVisibility("ocultar")}
              disabled={busy}
              className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-medium text-secondary hover:border-secondary disabled:opacity-55 transition-colors"
            >
              {busyKey === "ocultar" ? "Ocultando..." : "Ocultar do site"}
            </button>
          )}
        </div>
        <button
          type="button"
          onClick={onDelete}
          disabled={busy}
          className="rounded-tr-[0.95rem] px-3 py-2 text-sm font-semibold text-fisica hover:underline disabled:opacity-55"
        >
          Excluir perfil
        </button>
      </div>

      {appliedSubmissions.length > 0 && (
        <details className="border-t border-secondary/15 pt-4 text-sm text-text/70">
          <summary className="cursor-pointer font-semibold text-secondary">
            Envios já aplicados ({appliedSubmissions.length})
          </summary>
          <ul className="mt-2 space-y-1">
            {appliedSubmissions.map((submission) => (
              <li key={submission.id}>
                Enviado em {formatDate(submission.submitted_at)} · aplicado em{" "}
                {formatDate(submission.applied_at)}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

interface SubmissionCardProps {
  submission: TeamSubmissionAdmin;
  profile: TeamProfileAdmin;
  busy: boolean;
  isApplying: boolean;
  onApply: () => void;
}

function asText(value: unknown): string {
  if (Array.isArray(value)) return value.map(String).join(", ");
  if (typeof value === "boolean") return value ? "Sim" : "Não";
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
}

function SubmissionCard({
  submission,
  profile,
  busy,
  isApplying,
  onApply,
}: SubmissionCardProps) {
  const answers = submission.answers;
  const rows: { label: string; current: string; sent: string }[] = [
    { label: "Nome", current: profile.display_name, sent: asText(answers.nome) },
    { label: "Funções", current: asText(profile.roles), sent: asText(answers.funcoes) },
    { label: "Períodos", current: asText(profile.periods), sent: asText(answers.periodos) },
    { label: "No Axioma", current: asText(profile.axioma_bio), sent: asText(answers.bio_axioma) },
    { label: "Hoje", current: asText(profile.current_bio), sent: asText(answers.bio_atual) },
    {
      label: "Portfólio",
      current: asText(profile.portfolio_url),
      sent:
        answers.portfolio || !answers.portfolio_informado
          ? asText(answers.portfolio)
          : `${asText(answers.portfolio_informado)} (endereço inválido, não será usado)`,
    },
  ];
  const photos = [
    submission.has_photo_institutional ? "foto do IMPA Tech" : null,
    submission.has_photo_casual ? "outra foto" : null,
  ].filter(Boolean);

  return (
    <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-3">
      <p className="text-sm text-text/70">
        Enviado em {formatDate(submission.submitted_at)} · ainda na equipe:{" "}
        {asText(answers.ainda_na_equipe)}
        {photos.length > 0 ? ` · inclui ${photos.join(" e ")}` : ""}
      </p>
      <dl className="mt-2 space-y-1.5 text-sm">
        {rows.map((row) => {
          const changed = row.current !== row.sent;
          return (
            <div key={row.label} className="grid gap-1 sm:grid-cols-[6rem_minmax(0,1fr)]">
              <dt className="font-semibold text-secondary">{row.label}</dt>
              <dd className={changed ? "text-secondary" : "text-text/70"}>
                {changed ? (
                  <>
                    <span className="block whitespace-pre-line">{row.sent}</span>
                    <span className="mt-0.5 block whitespace-pre-line text-text/70 line-through">
                      {row.current}
                    </span>
                  </>
                ) : (
                  "sem mudança"
                )}
              </dd>
            </div>
          );
        })}
      </dl>
      <button
        type="button"
        onClick={onApply}
        disabled={busy}
        className="mt-3 rounded-tl-[0.95rem] bg-secondary px-3 py-1.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-55"
      >
        {isApplying ? "Aplicando..." : "Aplicar esta versão"}
      </button>
    </div>
  );
}
