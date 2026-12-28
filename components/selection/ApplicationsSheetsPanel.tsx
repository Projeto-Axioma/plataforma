"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  getApplicationsSheet,
  linkApplicationsSheet,
  pushApplicationsSheet,
  type ApplicationsSheetsResponse,
} from "@/lib/api";
import { safeHttpUrl } from "@/lib/safe-url";

const SYNC_DATE_FORMAT = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

function errorText(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Não foi possível falar com a planilha das inscrições.";
}

/** Vínculo com a planilha restrita do Drive que recebe as inscrições. */
export default function ApplicationsSheetsPanel() {
  const [sheet, setSheet] = useState<ApplicationsSheetsResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    getApplicationsSheet()
      .then(setSheet)
      .catch((error) => setErrorMessage(errorText(error)));
  }, []);

  async function run(request: Promise<ApplicationsSheetsResponse>) {
    setBusy(true);
    setFeedback(null);
    setErrorMessage(null);
    try {
      const updated = await request;
      setSheet(updated);
      setFeedback(
        updated.applications_count === null
          ? "Vínculo desfeito. A planilha continua no Drive, mas não recebe mais as inscrições."
          : `Planilha atualizada. Inscrições enviadas: ${updated.applications_count}.`,
      );
    } catch (error) {
      setErrorMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  function handleLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const link = new FormData(event.currentTarget).get("spreadsheet");
    run(linkApplicationsSheet(String(link)));
  }

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(sheet?.service_account_email ?? "");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  }

  const url = safeHttpUrl(sheet?.spreadsheet_url);

  return (
    <section className="cartao p-6" aria-labelledby="planilha-inscricoes">
      <h3
        id="planilha-inscricoes"
        className="font-display text-lg font-semibold text-secondary"
      >
        Planilha das inscrições no Drive
      </h3>

      {!sheet ? (
        !errorMessage && (
          <p className="mt-2 text-sm text-text">Consultando o vínculo...</p>
        )
      ) : !sheet.configured ? (
        <p className="mt-2 text-sm text-text">
          Este servidor está sem a conta do Google que escreve nas planilhas.
        </p>
      ) : url ? (
        <>
          <p className="mt-1 max-w-3xl text-sm text-text">
            Cada inscrição nova e cada mudança de situação chegam sozinhas à aba{" "}
            <strong>{sheet.tab_name}</strong>. Como essa aba é reescrita a cada
            envio, faça anotações em outra.{" "}
            {sheet.last_synced_at &&
              `Último envio: ${SYNC_DATE_FORMAT.format(new Date(sheet.last_synced_at))}.`}
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <a
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className="botao-mini botao-principal"
            >
              Abrir no Drive
            </a>
            <button
              type="button"
              disabled={busy}
              onClick={() => run(pushApplicationsSheet())}
              className="botao-mini botao-contorno"
            >
              {busy ? "Aguarde..." : "Atualizar agora"}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => run(linkApplicationsSheet(null))}
              className="botao-mini botao-contorno"
            >
              Desvincular
            </button>
          </div>
        </>
      ) : (
        <form onSubmit={handleLink} className="mt-2 max-w-3xl space-y-4">
          <p className="text-sm text-text">
            Vincule uma planilha para as inscrições chegarem ao Drive. Ela terá
            dados pessoais de menores de idade: deixe o acesso geral em
            &quot;Restrito&quot; e compartilhe só esse arquivo, como Editor, com
            a conta do site:
          </p>
          <p className="flex flex-wrap items-center gap-3 text-sm">
            <span className="break-all font-medium text-secondary">
              {sheet.service_account_email}
            </span>
            <button
              type="button"
              onClick={handleCopy}
              className="botao-mini botao-contorno"
            >
              {copied ? "Copiado" : "Copiar"}
            </button>
          </p>
          <div className="flex flex-wrap items-end gap-3">
            <label className="min-w-0 flex-1 basis-72">
              <span className="rotulo-campo mb-1.5">
                Endereço da planilha no Google Drive
              </span>
              <input
                name="spreadsheet"
                type="text"
                required
                maxLength={240}
                placeholder="https://docs.google.com/spreadsheets/d/..."
                className="campo-compacto"
              />
            </label>
            <button
              type="submit"
              disabled={busy}
              className="botao botao-pequeno botao-principal"
            >
              {busy ? "Enviando..." : "Vincular e enviar"}
            </button>
          </div>
        </form>
      )}

      {feedback && (
        <p role="status" className="aviso aviso-ok mt-4">
          {feedback}
        </p>
      )}
      {sheet?.sharing_checked === false && (
        <p role="status" className="aviso aviso-atencao mt-4">
          Não foi possível conferir quem tem acesso à planilha. Confirme no Drive
          que o acesso geral está em &quot;Restrito&quot;.
        </p>
      )}
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMessage}
        </p>
      )}
    </section>
  );
}
