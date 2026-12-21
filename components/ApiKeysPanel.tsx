"use client";

import { Fragment, useCallback, useEffect, useState } from "react";
import { ROLE_LABELS } from "@/config/navigation";
import {
  ApiError,
  type ApiKeyPublic,
  type ApiKeyScope,
  type ApiKeyUsageResponse,
  type AuthUser,
  createApiKey,
  getApiKeyUsage,
  getAuthConfig,
  listApiKeys,
  revokeAllApiKeys,
  revokeApiKey,
} from "@/lib/api";

const ANOMALY_LABELS: Record<string, string> = {
  ip_novo: "IP novo",
  rede_nova: "Rede nova",
  uso_apos_inatividade: "Uso após muito tempo parada",
  origens_demais: "Origens demais",
  pico_de_chamadas: "Pico de chamadas",
  chave_revogada_em_uso: "Tentativa de uso após a revogação",
};

const REVOKED_REASON_LABELS: Record<string, string> = {
  manual: "Revogada manualmente",
  revogacao_em_massa: "Revogação em massa",
  anomalia_detectada: "Revogada por uso fora do padrão",
  vazamento_reportado: "Revogada por aviso de vazamento",
};

function describeAnomalies(kinds: string | string[] | null): string {
  if (!kinds) return "";
  const list = Array.isArray(kinds) ? kinds : kinds.split(",");
  return list
    .map((kind) => (Object.hasOwn(ANOMALY_LABELS, kind) ? ANOMALY_LABELS[kind] : kind))
    .join(", ");
}

function formatDateTimeBr(isoValue: string | null): string {
  if (!isoValue) return "—";
  const parsed = new Date(isoValue);
  if (Number.isNaN(parsed.getTime())) return isoValue;
  return new Intl.DateTimeFormat("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
  }).format(parsed);
}

function getKeyStatus(item: ApiKeyPublic): {
  label: string;
  toneClass: string;
} {
  if (item.is_revoked) {
    return {
      label: "Revogada",
      toneClass: "border-fisica/35 bg-fisica/10 text-fisica",
    };
  }
  if (item.expires_at && new Date(item.expires_at).getTime() <= Date.now()) {
    return {
      label: "Expirada",
      toneClass: "border-dados/45 bg-dados/15 text-text",
    };
  }
  return {
    label: "Ativa",
    toneClass: "border-primary/35 bg-primary/15 text-secondary",
  };
}

// A chave revelada some da memória da página depois deste tempo e ao sair dela.
const REVEALED_KEY_TTL_MS = 5 * 60 * 1000;

// Trecho de configuração do cliente MCP: o cliente roda fora do navegador, então
// o endereço tem de ser o da API (`PUBLIC_API_URL`), nunca o proxy `/api/backend`.
const LOCAL_API_URL = "http://localhost:5001";
const API_URL_PLACEHOLDER = "https://COLE-AQUI-A-URL-DA-API";

function resolveSnippetApiUrl(publicApiUrl: string | null): {
  url: string;
  needsManualUrl: boolean;
} {
  if (publicApiUrl) return { url: publicApiUrl, needsManualUrl: false };
  const host = typeof window === "undefined" ? "" : window.location.hostname;
  if (host === "localhost" || host === "127.0.0.1") {
    return { url: LOCAL_API_URL, needsManualUrl: false };
  }
  return { url: API_URL_PLACEHOLDER, needsManualUrl: true };
}

const inputClass =
  "w-full rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-2 text-sm text-text focus:border-secondary";

export default function ApiKeysPanel({ currentUser }: { currentUser: AuthUser }) {
  const isSupervisor = currentUser.role === "SUPERVISOR";
  const isAdm = currentUser.role === "ADM";

  const [keys, setKeys] = useState<ApiKeyPublic[]>([]);
  const [canManageAll, setCanManageAll] = useState(false);
  const [showAllUsers, setShowAllUsers] = useState(false);

  const [name, setName] = useState("");
  const [scope, setScope] = useState<ApiKeyScope>("read_only");
  const [expiresDays, setExpiresDays] = useState<string>("30");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [revokingId, setRevokingId] = useState<string | null>(null);
  const [massRevoking, setMassRevoking] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [noticeMessage, setNoticeMessage] = useState<string | null>(null);

  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [usageLoadingId, setUsageLoadingId] = useState<string | null>(null);
  const [usageById, setUsageById] = useState<Record<string, ApiKeyUsageResponse>>({});

  const [revealedKey, setRevealedKey] = useState<string | null>(null);
  const [copiedFlag, setCopiedFlag] = useState<"key" | "mcp" | null>(null);
  const [publicApiUrl, setPublicApiUrl] = useState<string | null>(null);

  const loadKeys = useCallback(async () => {
    setErrorMessage(null);
    setLoading(true);
    try {
      const response = await listApiKeys(isAdm && showAllUsers);
      setKeys(response.items);
      setCanManageAll(response.can_manage_all);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar as chaves de API.",
      );
    } finally {
      setLoading(false);
    }
  }, [isAdm, showAllUsers]);

  useEffect(() => {
    loadKeys();
  }, [loadKeys]);

  useEffect(() => {
    let active = true;
    getAuthConfig()
      .then((config) => {
        if (active) setPublicApiUrl(config.public_api_url ?? null);
      })
      .catch(() => {
        // Sem a configuração, o trecho usa um marcador que a pessoa precisa trocar.
      });
    return () => {
      active = false;
    };
  }, []);

  // A chave só deve existir na memória pelo tempo de ser copiada: some depois de
  // alguns minutos e quando a página é deixada (inclusive ao voltar pelo histórico).
  useEffect(() => {
    if (!revealedKey) return;
    const timer = window.setTimeout(() => {
      setRevealedKey(null);
      setCopiedFlag(null);
      setNoticeMessage(
        "A chave foi ocultada após 5 minutos. Se não a guardou, revogue-a e emita outra.",
      );
    }, REVEALED_KEY_TTL_MS);
    const hideOnLeave = () => {
      setRevealedKey(null);
      setCopiedFlag(null);
    };
    window.addEventListener("pagehide", hideOnLeave);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("pagehide", hideOnLeave);
    };
  }, [revealedKey]);

  const handleCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);
    setNoticeMessage(null);
    setSubmitting(true);
    try {
      // Toda chave tem prazo: a API recusa pedido sem validade.
      const parsedDays = Number.parseInt(expiresDays, 10);
      const response = await createApiKey({
        name: name.trim(),
        scope: isSupervisor ? "read_only" : scope,
        expires_in_days: Number.isNaN(parsedDays) ? 30 : parsedDays,
      });
      setRevealedKey(response.plain_key);
      setCopiedFlag(null);
      setName("");
      await loadKeys();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível criar a chave de API.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleRevoke = async (keyId: string) => {
    setErrorMessage(null);
    setRevokingId(keyId);
    try {
      await revokeApiKey(keyId);
      await loadKeys();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível revogar a chave.",
      );
    } finally {
      setRevokingId(null);
    }
  };

  const handleToggleUsage = async (keyId: string) => {
    if (expandedId === keyId) {
      setExpandedId(null);
      return;
    }
    setExpandedId(keyId);
    setErrorMessage(null);
    setUsageLoadingId(keyId);
    try {
      const usage = await getApiKeyUsage(keyId);
      setUsageById((current) => ({ ...current, [keyId]: usage }));
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar o uso da chave.",
      );
    } finally {
      setUsageLoadingId(null);
    }
  };

  const handleRevokeAll = async () => {
    const everyone = isAdm && showAllUsers;
    const confirmed = window.confirm(
      everyone
        ? "Revogar AGORA todas as chaves de API de toda a equipe? Todos os agentes conectados param de funcionar e cada pessoa terá de emitir uma chave nova."
        : "Revogar AGORA todas as suas chaves de API? Os agentes que as usam param de funcionar.",
    );
    if (!confirmed) return;
    setErrorMessage(null);
    setNoticeMessage(null);
    setMassRevoking(true);
    try {
      const result = await revokeAllApiKeys({ allUsers: everyone });
      setNoticeMessage(`${result.revoked_count} chave(s) revogada(s).`);
      setRevealedKey(null);
      await loadKeys();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível revogar as chaves.",
      );
    } finally {
      setMassRevoking(false);
    }
  };

  const activeKeyCount = keys.filter((item) => !item.is_revoked).length;
  const columnCount = showAllUsers ? 8 : 7;

  const { url: apiBase, needsManualUrl } = resolveSnippetApiUrl(publicApiUrl);
  const mcpSnippet = revealedKey
    ? JSON.stringify(
        {
          mcpServers: {
            "axioma-mcp": {
              command: "uv",
              args: [
                "run",
                "--directory",
                "/CAMINHO/PARA/plataforma/mcp",
                "axioma-mcp",
              ],
              env: {
                AXIOMA_API_URL: apiBase,
                AXIOMA_API_KEY: revealedKey,
              },
            },
          },
        },
        null,
        2,
      )
    : "";

  const copyText = async (value: string, kind: "key" | "mcp") => {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedFlag(kind);
    } catch {
      setErrorMessage(
        "Não foi possível copiar automaticamente; selecione e copie o texto manualmente.",
      );
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-5 sm:p-6">
        <h2 className="font-display text-2xl font-semibold text-text">
          Emitir nova chave pessoal de API
        </h2>
        <p className="mt-1 text-sm text-secondary">
          As chaves permitem conectar seus agentes (Claude, Antigravity ou
          Codex) ao servidor <code className="font-mono">axioma-mcp</code> com
          rastreabilidade em <code className="font-mono">audit_logs</code> e
          bloqueio de dados pessoais nominais de alunos.
        </p>

        <form onSubmit={handleCreate} className="mt-5 grid gap-4 sm:grid-cols-12 sm:items-end">
          <label className="space-y-1.5 sm:col-span-5">
            <span className="block text-sm font-semibold text-secondary">
              Rótulo de identificação
            </span>
            <input
              type="text"
              required
              minLength={2}
              maxLength={120}
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Ex.: Claude Desktop · Notebook"
              className={inputClass}
            />
          </label>

          <label className="space-y-1.5 sm:col-span-4">
            <span className="block text-sm font-semibold text-secondary">
              Escopo de acesso
            </span>
            <select
              value={isSupervisor ? "read_only" : scope}
              disabled={isSupervisor}
              onChange={(event) => setScope(event.target.value as ApiKeyScope)}
              className={inputClass}
            >
              <option value="read_only">Somente leitura (consultas e métricas)</option>
              {!isSupervisor ? (
                <option value="read_write">
                  Leitura e escrita (tarefas e horas de extensão)
                </option>
              ) : null}
            </select>
          </label>

          <label className="space-y-1.5 sm:col-span-3">
            <span className="block text-sm font-semibold text-secondary">
              Validade
            </span>
            <select
              value={expiresDays}
              onChange={(event) => setExpiresDays(event.target.value)}
              className={inputClass}
            >
              <option value="30">30 dias</option>
              <option value="90">90 dias</option>
              <option value="180">180 dias</option>
              <option value="365">365 dias</option>
            </select>
          </label>

          <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-12">
            {isSupervisor ? (
              <p className="text-sm text-secondary">
                No perfil Supervisor, todas as chaves são emitidas em modo somente
                leitura.
              </p>
            ) : (
              <p className="text-sm text-secondary">
                Prefira <strong>Somente leitura</strong> quando o agente for
                usado apenas para consultas e relatórios.
              </p>
            )}
            <button
              type="submit"
              disabled={submitting || name.trim().length < 2}
              className="rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:opacity-55"
            >
              {submitting ? "Gerando..." : "Gerar chave de API"}
            </button>
          </div>
        </form>
      </section>

      {revealedKey ? (
        <section
          role="region"
          aria-label="Chave recém-gerada"
          className="rounded-tr-[2rem] border border-primary/45 bg-primary/10 p-5 sm:p-6"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-text">
                Guarde esta chave agora — ela não será exibida novamente
              </p>
              <p className="mt-1 text-sm text-secondary">
                Por segurança, armazenamos apenas o hash criptográfico. Caso
                perca este segredo, revogue a chave e emita uma nova. Esta tela
                oculta a chave sozinha em 5 minutos.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setRevealedKey(null)}
              className="font-display rounded-tr-[0.75rem] border border-secondary/25 bg-surface px-3 py-1 text-sm font-medium text-secondary hover:text-text transition-colors"
            >
              Ocultar segredo
            </button>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2 rounded-tr-[1rem] border border-secondary/20 bg-surface p-3">
            <code className="min-w-0 flex-1 break-all font-mono text-sm font-semibold text-text">
              {revealedKey}
            </code>
            <button
              type="button"
              onClick={() => copyText(revealedKey, "key")}
              className="rounded-tl-[0.75rem] bg-secondary px-3 py-1.5 text-sm font-display font-medium text-white hover:bg-text transition-colors"
            >
              {copiedFlag === "key" ? "Chave copiada" : "Copiar chave"}
            </button>
          </div>

          <div className="mt-4">
            <div className="mb-2 flex items-center justify-between gap-2">
              <p className="text-sm font-semibold text-secondary">
                Snippet pronto para configurar seu cliente MCP:
              </p>
              <button
                type="button"
                onClick={() => copyText(mcpSnippet, "mcp")}
                className="font-display rounded-tr-[0.75rem] border border-secondary/20 bg-surface px-3 py-1 text-sm font-medium text-secondary hover:text-text transition-colors"
              >
                {copiedFlag === "mcp" ? "JSON copiado" : "Copiar JSON MCP"}
              </button>
            </div>
            <pre className="overflow-x-auto rounded-tr-[0.95rem] border border-secondary/15 bg-surface p-3 font-mono text-sm text-text">
              {mcpSnippet}
            </pre>
            {needsManualUrl ? (
              <p className="mt-2 text-sm font-semibold text-fisica">
                O endereço público da API não está configurado neste ambiente.
                Troque <code className="font-mono">{API_URL_PLACEHOLDER}</code>{" "}
                pelo endereço da API antes de usar o JSON.
              </p>
            ) : null}
          </div>
        </section>
      ) : null}

      {errorMessage ? (
        <div className="rounded-tr-[1.5rem] border border-fisica/40 bg-fisica/10 p-4 text-sm text-fisica">
          {errorMessage}
        </div>
      ) : null}

      {noticeMessage ? (
        <div
          role="status"
          className="rounded-tr-[1.5rem] border border-primary/35 bg-primary/10 p-4 text-sm text-text"
        >
          {noticeMessage}
        </div>
      ) : null}

      <section className="overflow-hidden rounded-tr-[2rem] border border-secondary/15 bg-background">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-secondary/15 px-5 py-4">
          <div>
            <h3 className="font-display text-lg font-semibold text-text">
              {showAllUsers && canManageAll
                ? "Todas as chaves da equipe"
                : "Suas chaves emitidas"}
            </h3>
            <p className="text-sm text-secondary">
              {loading ? "Carregando chaves..." : `${keys.length} chave(s) listada(s)`}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {isAdm ? (
              <>
                <button
                  type="button"
                  onClick={() => setShowAllUsers(false)}
                  className={`font-display rounded-tr-[0.75rem] border px-3 py-1.5 text-sm font-medium transition-colors ${!showAllUsers ? "border-secondary bg-secondary text-white" : "border-secondary/20 bg-surface text-secondary"}`}
                >
                  Minhas chaves
                </button>
                <button
                  type="button"
                  onClick={() => setShowAllUsers(true)}
                  className={`font-display rounded-tr-[0.75rem] border px-3 py-1.5 text-sm font-medium transition-colors ${showAllUsers ? "border-secondary bg-secondary text-white" : "border-secondary/20 bg-surface text-secondary"}`}
                >
                  Todas da equipe
                </button>
              </>
            ) : null}
            <button
              type="button"
              disabled={massRevoking || loading || activeKeyCount === 0}
              onClick={handleRevokeAll}
              className="font-display rounded-tr-[0.75rem] border border-fisica/35 bg-fisica/10 px-3 py-1.5 text-sm font-medium text-fisica hover:bg-fisica hover:text-white disabled:opacity-50 transition-colors"
            >
              {massRevoking
                ? "Revogando..."
                : isAdm && showAllUsers
                  ? "Revogar todas da equipe"
                  : "Revogar todas as minhas"}
            </button>
          </div>
        </div>

        <div
          className="overflow-x-auto"
          tabIndex={0}
          role="region"
          aria-label="Tabela de chaves de API"
        >
          <table className="tabela-cartoes w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-secondary/15 bg-surface/70 text-sm font-semibold text-secondary">
                <th className="px-4 py-3">Rótulo</th>
                {showAllUsers ? <th className="px-4 py-3">Responsável</th> : null}
                <th className="px-4 py-3">Prefixo</th>
                <th className="px-4 py-3">Escopo</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Último uso / Validade</th>
                <th className="px-4 py-3">Onde é usada</th>
                <th className="px-4 py-3 text-right">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-secondary/10">
              {!loading && keys.length === 0 ? (
                <tr>
                  <td
                    colSpan={columnCount}
                    className="px-4 py-8 text-center text-sm text-secondary"
                  >
                    Nenhuma chave de API emitida até o momento.
                  </td>
                </tr>
              ) : null}

              {keys.map((item) => {
                const statusInfo = getKeyStatus(item);
                const isExpanded = expandedId === item.id;
                const usage = usageById[item.id];
                return (
                  <Fragment key={item.id}>
                  <tr className="hover:bg-surface/40">
                    <td data-rotulo="Rótulo" className="px-4 py-3">
                      <p className="font-medium text-text">{item.name}</p>
                      <p className="text-sm text-secondary">
                        Criada em {formatDateTimeBr(item.created_at)}
                      </p>
                    </td>
                    {showAllUsers ? (
                      <td data-rotulo="Responsável" className="px-4 py-3 text-sm">
                        <p className="font-medium text-text">{item.owner_name}</p>
                        <p className="text-sm text-secondary">
                          {item.owner_email} · {ROLE_LABELS[item.owner_role]}
                        </p>
                      </td>
                    ) : null}
                    <td
                      data-rotulo="Prefixo"
                      className="whitespace-nowrap px-4 py-3 font-mono text-sm text-text"
                    >
                      {item.key_prefix}…
                    </td>
                    <td
                      data-rotulo="Escopo"
                      className="whitespace-nowrap px-4 py-3 text-sm text-secondary"
                    >
                      {item.scope === "read_write"
                        ? "Leitura e escrita"
                        : "Somente leitura"}
                    </td>
                    <td data-rotulo="Status" className="whitespace-nowrap px-4 py-3">
                      <span
                        className={`rounded-tl-[0.6rem] border px-2.5 py-0.5 text-sm font-medium ${statusInfo.toneClass}`}
                      >
                        {statusInfo.label}
                      </span>
                    </td>
                    <td
                      data-rotulo="Último uso / Validade"
                      className="px-4 py-3 text-sm tabular-nums text-secondary"
                    >
                      <p>Uso: {formatDateTimeBr(item.last_used_at)}</p>
                      <p>
                        Expira:{" "}
                        {item.expires_at
                          ? formatDateTimeBr(item.expires_at)
                          : "Sem prazo (chave antiga)"}
                      </p>
                      {!item.expires_at && !item.is_revoked ? (
                        <p className="mt-1 text-sm font-semibold text-fisica">
                          Emitida antes da regra de prazo: revogue e emita outra.
                        </p>
                      ) : null}
                    </td>
                    <td data-rotulo="Onde é usada" className="px-4 py-3 text-sm text-secondary">
                      <p className="tabular-nums">
                        {item.use_count} uso(s) · {item.origin_count} origem(ns)
                      </p>
                      <p className="tabular-nums">
                        {item.last_used_ip ?? "Nunca usada"}
                      </p>
                      {item.anomaly_count > 0 ? (
                        <p
                          className="etiqueta mt-1 border-fisica/35 bg-fisica/10 text-fisica"
                          title={`Último alerta em ${formatDateTimeBr(item.last_anomaly_at)}`}
                        >
                          {item.anomaly_count} alerta(s):{" "}
                          {describeAnomalies(item.last_anomaly_kind)}
                        </p>
                      ) : null}
                      <button
                        type="button"
                        aria-expanded={isExpanded}
                        onClick={() => handleToggleUsage(item.id)}
                        className="mt-1 block text-sm font-medium text-secondary underline hover:text-text"
                      >
                        {isExpanded ? "Ocultar detalhes" : "Ver detalhes"}
                      </button>
                    </td>
                    <td
                      data-rotulo="Ação"
                      className="tabela-cartoes-acoes whitespace-nowrap px-4 py-3 text-right"
                    >
                      {!item.is_revoked ? (
                        <button
                          type="button"
                          disabled={revokingId === item.id}
                          onClick={() => handleRevoke(item.id)}
                          className="font-display rounded-tr-[0.75rem] border border-fisica/35 bg-fisica/10 px-3 py-1 text-sm font-medium text-fisica hover:bg-fisica hover:text-white disabled:opacity-50 transition-colors"
                        >
                          {revokingId === item.id ? "Revogando..." : "Revogar"}
                        </button>
                      ) : (
                        <span className="text-sm text-secondary">
                          {formatDateTimeBr(item.revoked_at)}
                          {item.revoked_reason ? (
                            <span className="block text-sm">
                              {Object.hasOwn(REVOKED_REASON_LABELS, item.revoked_reason)
                                ? REVOKED_REASON_LABELS[item.revoked_reason]
                                : item.revoked_reason}
                            </span>
                          ) : null}
                        </span>
                      )}
                    </td>
                  </tr>
                  {isExpanded ? (
                    <tr className="tabela-cartoes-detalhe bg-surface/40">
                      <td colSpan={columnCount} className="px-4 py-4 text-sm text-secondary">
                        {usageLoadingId === item.id || !usage ? (
                          <p>Carregando o uso da chave...</p>
                        ) : (
                          <div className="grid gap-4 lg:grid-cols-2">
                            <div>
                              <p className="mb-2 font-semibold text-text">
                                Origens registradas ({usage.origins.length})
                              </p>
                              {usage.origins.length === 0 ? (
                                <p>Esta chave ainda não foi usada.</p>
                              ) : (
                                <ul className="space-y-2">
                                  {usage.origins.map((origin) => (
                                    <li
                                      key={origin.ip}
                                      className="rounded-tr-[1.25rem] border border-secondary/15 bg-background p-3"
                                    >
                                      <p className="tabular-nums text-text">
                                        {origin.ip}
                                        {origin.network ? ` · rede ${origin.network}` : ""}
                                      </p>
                                      <p className="break-all">
                                        {origin.user_agent || "Cliente não identificado"}
                                      </p>
                                      <p className="tabular-nums">
                                        {origin.request_count} chamada(s) · primeira em{" "}
                                        {formatDateTimeBr(origin.first_seen_at)} · última em{" "}
                                        {formatDateTimeBr(origin.last_seen_at)}
                                      </p>
                                    </li>
                                  ))}
                                </ul>
                              )}
                            </div>
                            <div>
                              <p className="mb-2 font-semibold text-text">
                                Alertas ({usage.alerts.length})
                              </p>
                              {usage.alerts.length === 0 ? (
                                <p>Nenhum uso fora do padrão detectado.</p>
                              ) : (
                                <ul className="space-y-2">
                                  {usage.alerts.map((alert, index) => (
                                    <li
                                      key={`${alert.created_at}-${index}`}
                                      className="rounded-tr-[1.25rem] border border-fisica/25 bg-fisica/5 p-3"
                                    >
                                      <p className="font-semibold text-fisica">
                                        {describeAnomalies(alert.kinds)}
                                      </p>
                                      <p className="tabular-nums">
                                        {formatDateTimeBr(alert.created_at)} ·{" "}
                                        <span>{alert.ip}</span>
                                      </p>
                                      <p className="break-all">{alert.user_agent}</p>
                                    </li>
                                  ))}
                                </ul>
                              )}
                              <p className="mt-2">
                                Se não reconhecer uma origem, revogue a chave e emita
                                outra.
                              </p>
                            </div>
                          </div>
                        )}
                      </td>
                    </tr>
                  ) : null}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
