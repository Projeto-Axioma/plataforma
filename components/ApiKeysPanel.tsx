"use client";

import { useCallback, useEffect, useState } from "react";
import { ROLE_LABELS } from "@/config/navigation";
import {
  ApiError,
  type ApiKeyPublic,
  type ApiKeyScope,
  type AuthUser,
  createApiKey,
  getApiBaseUrl,
  listApiKeys,
  revokeApiKey,
} from "@/lib/api";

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
  const [expiresDays, setExpiresDays] = useState<string>("90");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [revokingId, setRevokingId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [revealedKey, setRevealedKey] = useState<string | null>(null);
  const [copiedFlag, setCopiedFlag] = useState<"key" | "mcp" | null>(null);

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

  const handleCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);
    setSubmitting(true);
    try {
      const parsedDays =
        expiresDays === "none" ? null : Number.parseInt(expiresDays, 10);
      const response = await createApiKey({
        name: name.trim(),
        scope: isSupervisor ? "read_only" : scope,
        expires_in_days: Number.isNaN(parsedDays) ? 90 : parsedDays,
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

  const apiBase = getApiBaseUrl() || "http://localhost:5001";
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
              <option value="none">Sem expiração</option>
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
                perca este segredo, revogue a chave e emita uma nova.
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
          </div>
        </section>
      ) : null}

      {errorMessage ? (
        <div className="rounded-tr-[1.5rem] border border-fisica/40 bg-fisica/10 p-4 text-sm text-fisica">
          {errorMessage}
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

          {isAdm ? (
            <div className="flex flex-wrap gap-2">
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
            </div>
          ) : null}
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
                <th className="px-4 py-3 text-right">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-secondary/10">
              {!loading && keys.length === 0 ? (
                <tr>
                  <td
                    colSpan={showAllUsers ? 7 : 6}
                    className="px-4 py-8 text-center text-sm text-secondary"
                  >
                    Nenhuma chave de API emitida até o momento.
                  </td>
                </tr>
              ) : null}

              {keys.map((item) => {
                const statusInfo = getKeyStatus(item);
                return (
                  <tr key={item.id} className="hover:bg-surface/40">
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
                          : "Sem expiração"}
                      </p>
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
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
