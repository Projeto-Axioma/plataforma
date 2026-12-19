"use client";

import { Fragment, useCallback, useEffect, useState } from "react";
import PortalRoleGate from "@/components/PortalRoleGate";
import { ROLE_LABELS } from "@/config/navigation";
import {
  ApiError,
  type AuditLogsListResponse,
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
      <div className="rounded-tr-[2rem] border border-secondary/15 bg-background p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-text">
              Governança e Integração com Agentes
            </p>
            <p className="mt-1 text-sm text-secondary">
              Todos os eventos administrativos via interface web e futuras
              chamadas via servidor <code className="font-mono">axioma-mcp</code>{" "}
              (emissão e revogação de chaves previstas para o Bloco 3C) ficam
              registrados abaixo.
            </p>
          </div>
          <span className="rounded-full border border-secondary/20 bg-surface px-3 py-1 text-xs font-semibold text-secondary">
            Bloco 3C · Chaves MCP na próxima etapa
          </span>
        </div>
      </div>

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
            <span className="block text-xs font-semibold text-secondary">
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
            <span className="block text-xs font-semibold text-secondary">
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
              className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text"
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
              className="rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-3 py-2 text-sm font-medium text-secondary hover:text-text"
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
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-secondary/15 px-5 py-4 text-xs text-secondary">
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
              className="rounded-tr-[0.75rem] border border-secondary/20 bg-surface px-3 py-1 font-medium text-text disabled:opacity-45"
            >
              Anterior
            </button>
            <button
              type="button"
              disabled={!data || offset + PAGE_SIZE >= data.total || loading}
              onClick={() => setOffset(offset + PAGE_SIZE)}
              className="rounded-tr-[0.75rem] border border-secondary/20 bg-surface px-3 py-1 font-medium text-text disabled:opacity-45"
            >
              Próxima
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-secondary/15 bg-surface/70 text-xs font-semibold text-secondary">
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
                      <td className="whitespace-nowrap px-4 py-3 text-xs tabular-nums text-secondary">
                        {formatTimestampBr(item.created_at)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <span className="rounded-full bg-surface px-2.5 py-0.5 font-mono text-xs text-text">
                          {item.channel}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs font-semibold text-text">
                        {item.action}
                      </td>
                      <td className="px-4 py-3 text-xs">
                        {item.actor_name ? (
                          <div>
                            <p className="font-medium text-text">
                              {item.actor_name}
                            </p>
                            <p className="text-[11px] text-secondary">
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
                      <td className="max-w-[14rem] truncate px-4 py-3 font-mono text-xs text-secondary">
                        {item.target ?? "—"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        {hasMetadata ? (
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedId(isExpanded ? null : item.id)
                            }
                            className="rounded-tr-[0.65rem] border border-secondary/20 bg-surface px-2.5 py-1 text-xs font-medium text-secondary hover:text-text"
                          >
                            {isExpanded ? "Ocultar" : "Ver JSON"}
                          </button>
                        ) : (
                          <span className="text-xs text-secondary">—</span>
                        )}
                      </td>
                    </tr>
                    {isExpanded && hasMetadata ? (
                      <tr className="bg-surface/70">
                        <td colSpan={6} className="px-4 py-3">
                          <pre className="overflow-x-auto rounded-lg border border-secondary/15 bg-background p-3 font-mono text-xs text-text">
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

export default function AuditWorkspace() {
  return (
    <PortalRoleGate
      allowedRoles={["ADM"]}
      loadingLabel="Carregando trilha de auditoria..."
      eyebrow="Fase 3 · Bloco 3B · Rastreabilidade"
      title="Auditoria Administrativa"
      subtitle="Registro cronológico das operações críticas na plataforma (exportações, seleções, notas, chamada, equipe e acessos)."
      deniedHeading="Apenas a administração (ADM) acessa a Trilha de Auditoria"
    >
      {() => <AuditLogsContent />}
    </PortalRoleGate>
  );
}
