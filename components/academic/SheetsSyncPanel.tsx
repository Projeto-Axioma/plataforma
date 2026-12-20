"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  ApiError,
  applyCourseSheetsPull,
  getCourseSheetsCsvUrl,
  getSheetsStatus,
  previewCourseSheetsPull,
  pushCourseToSheets,
  type AcademicCourseSummary,
  type SheetsPullPreviewResponse,
  type SheetsStatusResponse,
} from "@/lib/api";

interface SheetsSyncPanelProps {
  course: AcademicCourseSummary;
  onSynced: () => void;
}

export default function SheetsSyncPanel({
  course,
  onSynced,
}: SheetsSyncPanelProps) {
  const [status, setStatus] = useState<SheetsStatusResponse | null>(null);
  const [csvText, setCsvText] = useState("");
  const [preview, setPreview] = useState<SheetsPullPreviewResponse | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getSheetsStatus()
      .then((res) => {
        if (active) setStatus(res);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  async function handlePushSheets() {
    setFeedback(null);
    setErrorMessage(null);
    setBusyAction("push");
    try {
      const res = await pushCourseToSheets(course.id);
      setFeedback(
        `Sincronizado com sucesso na aba "${res.tab_name}" (${res.rows_written} linhas enviadas).`,
      );
      onSynced();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível enviar para o Google Sheets.",
      );
    } finally {
      setBusyAction(null);
    }
  }

  async function handlePreview(source: "google_sheets" | "csv") {
    setFeedback(null);
    setErrorMessage(null);
    setBusyAction(`preview-${source}`);
    try {
      const res = await previewCourseSheetsPull(course.id, {
        source,
        csv_content: source === "csv" ? csvText : undefined,
      });
      setPreview(res);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível gerar a pré-visualização.",
      );
    } finally {
      setBusyAction(null);
    }
  }

  async function handleApplyImport() {
    if (!preview || preview.changes.length === 0) return;
    setFeedback(null);
    setErrorMessage(null);
    setBusyAction("apply");
    try {
      const res = await applyCourseSheetsPull(
        course.id,
        preview.changes.map((item) => ({
          student_user_id: item.student_user_id,
          assessment_id: item.assessment_id,
          new_score: item.new_score,
        })),
      );
      setPreview(null);
      setFeedback(
        `Importação aplicada no PostgreSQL (${res.applied_count} nota(s) atualizada(s)).`,
      );
      onSynced();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível aplicar as alterações.",
      );
    } finally {
      setBusyAction(null);
    }
  }

  const sheetsReady = Boolean(
    status?.configured && course.sheets_spreadsheet_id,
  );

  return (
    <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-secondary/15 pb-4">
        <div>
          <h3 className="font-display text-xl font-semibold text-text">
            Sincronização de notas ({course.name})
          </h3>
          <p className="mt-1 text-sm text-secondary">
            Espelho Bidirecional · PostgreSQL ↔ Google Sheets / CSV
          </p>
          <p className="mt-1 text-sm text-text/75">
            {course.sheets_spreadsheet_id ? (
              <>
                Planilha vinculada:{" "}
                <code className="font-mono text-secondary">
                  {course.sheets_spreadsheet_id}
                </code>{" "}
                (aba{" "}
                <code className="font-mono text-secondary">
                  {course.sheets_tab_name ?? "Axioma"}
                </code>
                ).
              </>
            ) : (
              <>
                Nenhuma planilha vinculada ainda.{" "}
                <Link
                  href="/painel/turmas"
                  className="font-semibold text-secondary underline underline-offset-4"
                >
                  Vincular na aba Turmas
                </Link>
              </>
            )}
          </p>
        </div>

        {status && (
          <span
            className={`rounded-tl-[0.6rem] border px-3 py-0.5 text-sm font-medium ${
              status.configured
                ? "border-computacao/40 bg-computacao/15 text-secondary"
                : "border-dados/45 bg-dados/15 text-secondary"
            }`}
          >
            {status.configured
              ? `Service Account: ${status.service_account_email}`
              : "Service Account não configurada"}
          </span>
        )}
      </div>

      {feedback && (
        <div
          role="status"
          className="mt-4 rounded-tr-[1.25rem] border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="mt-4 rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="button"
          disabled={!sheetsReady || busyAction !== null}
          onClick={handlePushSheets}
          className="font-display rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-medium text-white hover:bg-text disabled:cursor-not-allowed disabled:opacity-50 transition-colors"
        >
          {busyAction === "push"
            ? "Enviando..."
            : "Sincronizar com o Google Sheets"}
        </button>

        <button
          type="button"
          disabled={!sheetsReady || busyAction !== null}
          onClick={() => handlePreview("google_sheets")}
          className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-medium text-secondary hover:border-secondary disabled:cursor-not-allowed disabled:opacity-50 transition-colors"
        >
          {busyAction === "preview-google_sheets"
            ? "Lendo planilha..."
            : "Pré-visualizar importação do Sheets"}
        </button>

        <a
          href={getCourseSheetsCsvUrl(course.id)}
          target="_blank"
          rel="noopener noreferrer"
          className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-2 text-sm font-medium text-secondary hover:border-secondary transition-colors"
        >
          Baixar planilha CSV
        </a>
      </div>

      <div className="mt-5 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label
            htmlFor="csv-import-input"
            className="text-sm font-semibold text-secondary/80"
          >
            Importar / conferir diff por CSV local
          </label>
          <input
            aria-label="Carregar arquivo CSV"
            type="file"
            accept=".csv,text/csv"
            onChange={async (event) => {
              const file = event.target.files?.[0];
              if (file) {
                setCsvText(await file.text());
              }
            }}
            className="max-w-full text-sm text-text file:mr-2 file:rounded-tr-[0.75rem] file:border file:border-secondary/20 file:bg-surface file:px-2.5 file:py-1 file:font-semibold file:text-secondary"
          />
        </div>

        <textarea
          id="csv-import-input"
          rows={3}
          value={csvText}
          onChange={(event) => setCsvText(event.target.value)}
          placeholder={
            "email;aluno;Lista 1;Prova 1\naluno@dev.axioma.example;Aluno;9,5;8,0"
          }
          className="mt-2 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 font-mono text-sm text-text focus:border-secondary"
        />

        <button
          type="button"
          disabled={!csvText.trim() || busyAction !== null}
          onClick={() => handlePreview("csv")}
          className="font-display mt-2.5 rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-4 py-1.5 text-sm font-medium text-secondary hover:border-secondary disabled:opacity-50 transition-colors"
        >
          {busyAction === "preview-csv"
            ? "Analisando CSV..."
            : "Pré-visualizar diff CSV"}
        </button>
      </div>

      {preview && (
        <div className="mt-5 rounded-tr-[1.25rem] border border-primary/40 bg-surface p-5">
          <h4 className="font-display text-base font-semibold text-text">
            Pré-visualização do Diff ({preview.changes.length} alteração(ões),{" "}
            {preview.unchanged_count} sem mudança)
          </h4>

          {preview.warnings.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-fisica">
              {preview.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          )}

          {preview.changes.length > 0 ? (
            <>
              <div
                className="mt-3 overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Tabela de notas a importar"
              >
                <table className="tabela-cartoes w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-secondary/15 text-secondary/75">
                      <th className="py-2 pr-3">Estudante</th>
                      <th className="py-2 pr-3">Avaliação</th>
                      <th className="py-2 pr-3">Atual</th>
                      <th className="py-2">Novo</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-secondary/10">
                    {preview.changes.map((change) => (
                      <tr
                        key={`${change.student_user_id}-${change.assessment_id}`}
                      >
                        <td
                          data-rotulo="Estudante"
                          className="py-2 pr-3 font-semibold text-secondary"
                        >
                          {change.student_name}
                        </td>
                        <td data-rotulo="Avaliação" className="py-2 pr-3">
                          {change.assessment_title}
                        </td>
                        <td
                          data-rotulo="Atual"
                          className="py-2 pr-3 tabular-nums text-text/75"
                        >
                          {change.old_score !== null
                            ? change.old_score.toFixed(2)
                            : "—"}
                        </td>
                        <td
                          data-rotulo="Novo"
                          className="py-2 font-semibold tabular-nums text-computacao"
                        >
                          {change.new_score.toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={handleApplyImport}
                  className="font-display rounded-tl-[0.95rem] bg-computacao px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-55 transition-colors"
                >
                  {busyAction === "apply"
                    ? "Aplicando..."
                    : "Confirmar importação no banco"}
                </button>
                <button
                  type="button"
                  onClick={() => setPreview(null)}
                  className="font-display rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-2 text-sm font-medium text-secondary transition-colors"
                >
                  Descartar
                </button>
              </div>
            </>
          ) : (
            <p className="mt-2 text-sm text-text/75">
              Todas as células conferidas já estão idênticas ao banco atual.
            </p>
          )}
        </div>
      )}
    </section>
  );
}
