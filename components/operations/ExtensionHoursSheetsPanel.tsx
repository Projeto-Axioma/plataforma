"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { safeHttpUrl } from "@/lib/safe-url";
import {
  ApiError,
  getExtensionHoursSheetsStatus,
  pushExtensionHoursToSheets,
  updateExtensionHoursSheetsConfig,
  type ExtensionHoursSheetsStatusResponse,
} from "@/lib/api";

interface ExtensionHoursSheetsPanelProps {
  editionId: string;
  editionCode: string;
  isAdm: boolean;
  readOnly: boolean;
  refreshToken: number;
}

const SYNC_DATE_FORMAT = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

function formatSyncedAt(value: string | null): string {
  if (!value) return "Ainda não sincronizada";
  return SYNC_DATE_FORMAT.format(new Date(value));
}

export default function ExtensionHoursSheetsPanel({
  editionId,
  editionCode,
  isAdm,
  readOnly,
  refreshToken,
}: ExtensionHoursSheetsPanelProps) {
  const [status, setStatus] =
    useState<ExtensionHoursSheetsStatusResponse | null>(null);
  const [spreadsheetInput, setSpreadsheetInput] = useState("");
  const [tabInput, setTabInput] = useState("Página1");
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<"save" | "push" | null>(null);
  const [copiedEmail, setCopiedEmail] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getExtensionHoursSheetsStatus(editionId);
      setStatus(data);
      setSpreadsheetInput(data.spreadsheet_id ?? "");
      setTabInput(data.tab_name || "Página1");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível consultar o vínculo com Google Sheets.",
      );
    } finally {
      setLoading(false);
    }
  }, [editionId]);

  useEffect(() => {
    loadStatus();
  }, [loadStatus, refreshToken]);

  async function handleCopyEmail() {
    if (!status?.service_account_email) return;
    try {
      await navigator.clipboard.writeText(status.service_account_email);
      setCopiedEmail(true);
      window.setTimeout(() => setCopiedEmail(false), 2500);
    } catch {
      setCopiedEmail(false);
    }
  }

  async function handleSaveConfig(event: FormEvent) {
    event.preventDefault();
    if (!isAdm) return;
    setFeedback(null);
    setErrorMessage(null);
    setBusyAction("save");
    try {
      const updated = await updateExtensionHoursSheetsConfig(
        {
          spreadsheet_id: spreadsheetInput.trim() || null,
          tab_name: tabInput.trim() || null,
        },
        editionId,
      );
      setStatus(updated);
      setSpreadsheetInput(updated.spreadsheet_id ?? "");
      setTabInput(updated.tab_name || "Página1");
      setFeedback(
        updated.spreadsheet_id
          ? `Planilha vinculada à edição ${editionCode}.`
          : `Vínculo removido da edição ${editionCode}.`,
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível salvar o vínculo da planilha.",
      );
    } finally {
      setBusyAction(null);
    }
  }

  async function handlePush() {
    if (readOnly) return;
    setFeedback(null);
    setErrorMessage(null);
    setBusyAction("push");
    try {
      const res = await pushExtensionHoursToSheets(editionId);
      setFeedback(
        `Espelho atualizado nas abas "${res.main_tab_name}" e "${res.summary_tab_name}" (${res.entries_count} registro(s) de ${res.members_count} integrante(s)).`,
      );
      await loadStatus();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível sincronizar as horas com o Google Sheets.",
      );
    } finally {
      setBusyAction(null);
    }
  }

  const badge = !status
    ? null
    : !status.configured
      ? {
          label: "Service Account não configurada",
          className: "border-dados/45 bg-dados/15 text-secondary",
        }
      : status.spreadsheet_id
        ? {
            label: "Espelho ativo",
            className: "border-computacao/45 bg-computacao/15 text-secondary",
          }
        : {
            label: "Planilha não vinculada",
            className: "border-secondary/25 bg-surface text-secondary",
          };

  const canPush = Boolean(
    !readOnly && status?.configured && status?.spreadsheet_id && busyAction === null,
  );

  return (
    <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-secondary/15 pb-4">
        <div>
          <p className="text-xs font-medium text-secondary">
            Espelho no Google Drive (03_Equipe_e_Horas) &middot; Edição{" "}
            {editionCode}
          </p>
          <h3 className="mt-1 font-display text-lg font-semibold text-text">
            Sincronização com Google Sheets
          </h3>
          <p className="mt-1 text-xs text-text/75">
            {status?.spreadsheet_id ? (
              <>
                Planilha:{" "}
                <code className="text-secondary">{status.spreadsheet_id}</code>{" "}
                &middot; Abas:{" "}
                <strong className="text-secondary">{status.tab_name}</strong> e{" "}
                <strong className="text-secondary">
                  {status.summary_tab_name}
                </strong>{" "}
                &middot; Último envio:{" "}
                <strong className="text-secondary">
                  {formatSyncedAt(status.last_synced_at)}
                </strong>
              </>
            ) : (
              "Vincule a planilha nativa desta edição para manter as horas espelhadas automaticamente no Drive."
            )}
          </p>
        </div>

        {badge && (
          <span
            className={`rounded-tr-[0.75rem] border px-3 py-1 text-xs font-semibold ${badge.className}`}
          >
            {badge.label}
          </span>
        )}
      </div>

      {feedback && (
        <div
          role="status"
          className="mt-4 rounded-tr-[1rem] border border-computacao/45 bg-computacao/15 px-4 py-2.5 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="mt-4 rounded-tr-[1rem] border border-fisica/40 bg-fisica/10 px-4 py-2.5 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      {loading && !status ? (
        <p className="mt-4 text-sm text-secondary">
          Carregando configuração da planilha...
        </p>
      ) : (
        <div className="mt-5 space-y-5">
          {status?.service_account_email && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-tr-[1.25rem] border border-secondary/15 bg-surface px-4 py-3 text-xs">
              <div className="min-w-0">
                <p className="font-semibold text-secondary">
                  Compartilhe a planilha em <code>03_Equipe_e_Horas/</code> como
                  Editor com:
                </p>
                <p className="mt-0.5 truncate font-mono text-text">
                  {status.service_account_email}
                </p>
              </div>
              <button
                type="button"
                onClick={handleCopyEmail}
                className="rounded-tr-[0.75rem] border border-secondary/25 bg-background px-3 py-1.5 text-xs font-semibold text-secondary transition-colors hover:border-secondary"
              >
                {copiedEmail ? "E-mail copiado" : "Copiar e-mail"}
              </button>
            </div>
          )}

          {isAdm && (
            <form
              onSubmit={handleSaveConfig}
              className="grid gap-3 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] sm:items-end"
            >
              <label className="space-y-1">
                <span className="block text-xs font-semibold text-secondary">
                  Link ou ID da planilha (Google Sheets)
                </span>
                <input
                  type="text"
                  maxLength={240}
                  value={spreadsheetInput}
                  onChange={(event) => setSpreadsheetInput(event.target.value)}
                  placeholder="Cole a URL ou o ID da planilha no Google Drive"
                  className="w-full rounded-tr-[0.95rem] border border-secondary/20 bg-background px-3 py-2 text-sm text-text focus:border-secondary"
                />
              </label>

              <label className="space-y-1">
                <span className="block text-xs font-semibold text-secondary">
                  Aba principal (formato equipe)
                </span>
                <input
                  type="text"
                  maxLength={80}
                  value={tabInput}
                  onChange={(event) => setTabInput(event.target.value)}
                  placeholder="Página1"
                  className="w-full rounded-tr-[0.95rem] border border-secondary/20 bg-background px-3 py-2 text-sm text-text focus:border-secondary"
                />
              </label>

              <button
                type="submit"
                disabled={busyAction !== null}
                className="rounded-tl-[0.95rem] border border-secondary bg-surface px-4 py-2 text-sm font-display font-medium text-secondary transition-colors hover:bg-secondary hover:text-white disabled:opacity-55"
              >
                {busyAction === "save" ? "Salvando..." : "Salvar vínculo"}
              </button>
            </form>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="max-w-2xl text-xs leading-relaxed text-text/75">
              Novos lançamentos e exclusões disparam atualização automática em
              segundo plano quando a planilha estiver vinculada. Você também pode
              forçar o envio completo agora.
            </p>

            <div className="flex flex-wrap items-center gap-3">
              {safeHttpUrl(status?.spreadsheet_url) && (
                <a
                  href={safeHttpUrl(status?.spreadsheet_url)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-display font-medium text-secondary transition-colors hover:border-secondary"
                >
                  Abrir planilha no Drive
                </a>
              )}

              {!readOnly && (
                <button
                  type="button"
                  disabled={!canPush}
                  onClick={handlePush}
                  className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-55"
                >
                  {busyAction === "push"
                    ? "Sincronizando..."
                    : "Sincronizar com Google Sheets"}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
