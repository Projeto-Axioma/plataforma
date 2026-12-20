"use client";

import { Fragment, useCallback, useEffect, useState } from "react";
import ApiKeysPanel from "@/components/ApiKeysPanel";
import PortalRoleGate from "@/components/PortalRoleGate";
import { ROLE_LABELS } from "@/config/navigation";
import {
  ApiError,
  type AuditLogsListResponse,
  type AuthUser,
  listAdminAuditLogs,
} from "@/lib/api";

const PAGE_SIZE = 25;

function formatTimestampBr(isoValue: string): string {
  const parsed = new Date(isoValue);
  if (Number.isNaN(parsed.getTime())) return isoValue;
  return new Intl.DateTimeFormat("pt-BR", {
    dateStyle: "short",
    timeStyle: "medium",
  }).format(parsed);
}

const inputClass =
  "w-full rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-2 text-sm text-text focus:border-secondary";

function AuditLogsContent() {
  const [channel, setChannel] = useState("");
  const [actionSearch, setActionSearch] = useState("");
  const [appliedAction, setAppliedAction] = useState("");
  const [offset, setOffset] = useState(0);

  const [data, setData] = useState<AuditLogsListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const fetchLogs = useCallback(async () => {
    setErrorMessage(null);
    setLoading(true);
    try {
      const response = await listAdminAuditLogs({
        channel: channel || undefined,
        action: appliedAction || undefined,
        limit: PAGE_SIZE,
        offset,
      });
      setData(response);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar os registros de auditoria.",
      );
    } finally {
      setLoading(false);
    }
  }, [channel, appliedAction, offset]);

  useEffect(() => {
    fetchLogs();
  }, [fetchLogs]);

  const total = data?.total ?? 0;
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(Math.ceil(total / PAGE_SIZE), 1);

  return (
    <div className="space-y-6">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          setOffset(0);
          setAppliedAction(actionSearch.trim());
        }}
        className="rounded-tr-[2rem] border border-secondary/15 bg-background p-5 sm:p-6"
      >
        <div className="grid gap-4 sm:grid-cols-12 sm:items-end">
          <label className="space-y-1.5 sm:col-span-4">
            <span className="block text-sm font-semibold text-secondary">
              Canal de origem
            </span>
            <select
              value={channel}
              onChange={(event) => {
                setChannel(event.target.value);
                setOffset(0);
              }}
              className={inputClass}
            >
              <option value="">Todos os canais</option>
              {data?.available_channels.map((ch) => (
                <option key={ch} value={ch}>
                  {ch}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1.5 sm:col-span-5">
            <span className="block text-sm font-semibold text-secondary">
              Filtrar por ação (ex.: analytics, selection, academic)
            </span>
            <input
              type="text"
              value={actionSearch}
              onChange={(event) => setActionSearch(event.target.value)}
              placeholder="Digite parte do identificador da ação..."
              className={inputClass}
            />
          </label>

          <div className="flex flex-wrap gap-2 sm:col-span-3 sm:justify-end">
            <button
              type="submit"
              className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text transition-colors"
            >
              Filtrar
            </button>
            <button
              type="button"
              onClick={() => {
                setChannel("");
                setActionSearch("");
                setAppliedAction("");
                setOffset(0);
              }}
              className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-3 py-2 text-sm font-medium text-secondary hover:text-text transition-colors"
            >
              Limpar
            </button>
          </div>
        </div>
      </form>

      {errorMessage ? (
        <div className="rounded-tr-[1.5rem] border border-fisica/40 bg-fisica/10 p-5 text-sm text-fisica">
          {errorMessage}
        </div>
      ) : null}

      <div className="overflow-hidden rounded-tr-[2rem] border border-secondary/15 bg-background">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-secondary/15 px-5 py-4 text-sm text-secondary">
          <span>
            {loading
              ? "Carregando eventos..."
              : `${total} registro(s) encontrado(s) · página ${currentPage} de ${totalPages}`}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={offset === 0 || loading}
              onClick={() => setOffset(Math.max(offset - PAGE_SIZE, 0))}
              className="font-display rounded-tr-[0.75rem] border border-secondary/20 bg-surface px-3 py-1 font-medium text-text disabled:opacity-45 transition-colors"
            >
              Anterior
            </button>
            <button
              type="button"
              disabled={!data || offset + PAGE_SIZE >= data.total || loading}
              onClick={() => setOffset(offset + PAGE_SIZE)}
              className="font-display rounded-tr-[0.75rem] border border-secondary/20 bg-surface px-3 py-1 font-medium text-text disabled:opacity-45 transition-colors"
            >
              Próxima
            </button>
          </div>
        </div>

        <div
          className="overflow-x-auto"
          tabIndex={0}
          role="region"
          aria-label="Tabela de eventos de auditoria"
        >
          <table className="tabela-cartoes w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-secondary/15 bg-surface/70 text-sm font-semibold text-secondary">
                <th className="px-4 py-3">Data / Hora</th>
                <th className="px-4 py-3">Canal</th>
                <th className="px-4 py-3">Ação</th>
                <th className="px-4 py-3">Responsável</th>
                <th className="px-4 py-3">Alvo</th>
                <th className="px-4 py-3 text-right">Metadados</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-secondary/10">
              {!loading && data && data.items.length === 0 ? (
                <tr>
                  <td
                    colSpan={6}
                    className="px-4 py-8 text-center text-sm text-secondary"
                  >
                    Nenhum evento de auditoria corresponde aos filtros atuais.
                  </td>
                </tr>
              ) : null}

              {data?.items.map((item) => {
                const isExpanded = expandedId === item.id;
                const hasMetadata =
                  item.metadata_json &&
                  Object.keys(item.metadata_json).length > 0;
                return (
                  <Fragment key={item.id}>
                    <tr className="hover:bg-surface/40">
                      <td
                        data-rotulo="Data / Hora"
                        className="whitespace-nowrap px-4 py-3 text-sm tabular-nums text-secondary"
                      >
                        {formatTimestampBr(item.created_at)}
                      </td>
                      <td data-rotulo="Canal" className="whitespace-nowrap px-4 py-3">
                        <span className="rounded-tl-[0.6rem] bg-surface px-2.5 py-0.5 text-sm text-text">
                          {item.channel}
                        </span>
                      </td>
                      <td
                        data-rotulo="Ação"
                        className="px-4 py-3 font-mono text-sm font-semibold text-text"
                      >
                        {item.action}
                      </td>
                      <td data-rotulo="Responsável" className="px-4 py-3 text-sm">
                        {item.actor_name ? (
                          <div>
                            <p className="font-medium text-text">
                              {item.actor_name}
                            </p>
                            <p className="text-sm text-secondary">
                              {item.actor_email ?? ""}
                              {item.actor_role
                                ? ` · ${ROLE_LABELS[item.actor_role]}`
                                : ""}
                            </p>
                          </div>
                        ) : (
                          <span className="text-secondary">Sistema</span>
                        )}
                      </td>
                      <td
                        data-rotulo="Alvo"
                        className="max-w-[14rem] truncate px-4 py-3 font-mono text-sm text-secondary"
                      >
                        {item.target ?? "—"}
                      </td>
                      <td
                        data-rotulo="Metadados"
                        className="tabela-cartoes-acoes whitespace-nowrap px-4 py-3 text-right"
                      >
                        {hasMetadata ? (
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedId(isExpanded ? null : item.id)
                            }
                            className="font-display rounded-tr-[0.65rem] border border-secondary/20 bg-surface px-2.5 py-1 text-sm font-medium text-secondary hover:text-text transition-colors"
                          >
                            {isExpanded ? "Ocultar" : "Ver JSON"}
                          </button>
                        ) : (
                          <span className="text-sm text-secondary">—</span>
                        )}
                      </td>
                    </tr>
                    {isExpanded && hasMetadata ? (
                      <tr className="tabela-cartoes-detalhe bg-surface/70">
                        <td colSpan={6} className="px-4 py-3">
                          <pre className="overflow-x-auto rounded-tr-[0.95rem] border border-secondary/15 bg-surface p-3 font-mono text-sm text-text">
                            {JSON.stringify(item.metadata_json, null, 2)}
                          </pre>
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function AuditAndKeysWorkspace({ currentUser }: { currentUser: AuthUser }) {
  const [activeTab, setActiveTab] = useState<"logs" | "chaves">("logs");

  return (
    <div className="space-y-6">
      <div
        role="tablist"
        aria-label="Seções de auditoria e chaves MCP"
        className="flex flex-wrap gap-2 border-b border-secondary/15 pb-4"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "logs"}
          onClick={() => setActiveTab("logs")}
          className={`rounded-tr-[0.95rem] border px-4 py-2 text-sm font-display font-medium transition-colors ${activeTab === "logs" ? "border-secondary bg-secondary text-white" : "border-secondary/20 bg-background text-secondary hover:text-text"}`}
        >
          Trilha de Auditoria
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "chaves"}
          onClick={() => setActiveTab("chaves")}
          className={`rounded-tr-[0.95rem] border px-4 py-2 text-sm font-display font-medium transition-colors ${activeTab === "chaves" ? "border-secondary bg-secondary text-white" : "border-secondary/20 bg-background text-secondary hover:text-text"}`}
        >
          Chaves de API e MCP
        </button>
      </div>

      {activeTab === "logs" ? (
        <AuditLogsContent />
      ) : (
        <ApiKeysPanel currentUser={currentUser} />
      )}
    </div>
  );
}

export default function AuditWorkspace() {
  return (
    <PortalRoleGate
      allowedRoles={["ADM"]}
      loadingLabel="Carregando auditoria e chaves MCP..."
      friso={2}
      title="Auditoria e Chaves MCP"
      subtitle="Registro cronológico das operações críticas na plataforma (web, MCP e sincronização) e gestão das chaves pessoais revogáveis da equipe."
      deniedHeading="Apenas a administração (ADM) acessa a Trilha de Auditoria"
    >
      {(user) => <AuditAndKeysWorkspace currentUser={user} />}
    </PortalRoleGate>
  );
}
