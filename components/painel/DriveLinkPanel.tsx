"use client";

import { useEffect, useId, useState, type FormEvent, type ReactNode } from "react";
import { ApiError, type DriveLinkResponse } from "@/lib/api";
import { safeHttpUrl } from "@/lib/safe-url";

interface DriveLinkPanelProps<T extends DriveLinkResponse> {
  title: string;
  /** Consulta, vínculo (`null` desfaz) e envio. Todos devolvem o estado novo. */
  load: () => Promise<T>;
  link: (address: string | null) => Promise<T>;
  push: () => Promise<T>;
  /** Texto de antes do vínculo, que termina apresentando a conta do site. */
  howToLink: (state: T) => ReactNode;
  /** Texto de depois do vínculo. */
  linked: (state: T) => ReactNode;
  addressLabel: string;
  addressPlaceholder: string;
  linkLabel: string;
  pushLabel: string;
  linkedMessage: (state: T) => string;
  pushedMessage: (state: T) => string;
  unlinkedMessage: string;
}

/** Vínculo da edição com uma planilha ou uma pasta restrita do Drive. */
export default function DriveLinkPanel<T extends DriveLinkResponse>({
  title,
  load,
  link,
  push,
  howToLink,
  linked,
  addressLabel,
  addressPlaceholder,
  linkLabel,
  pushLabel,
  linkedMessage,
  pushedMessage,
  unlinkedMessage,
}: DriveLinkPanelProps<T>) {
  const titleId = useId();
  const [state, setState] = useState<T | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    load()
      .then(setState)
      .catch((error) => setErrorMessage(errorText(error)));
  }, [load]);

  async function run(request: Promise<T>, message: (state: T) => string) {
    setBusy(true);
    setFeedback(null);
    setErrorMessage(null);
    try {
      const updated = await request;
      setState(updated);
      setFeedback(message(updated));
    } catch (error) {
      setErrorMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  function handleLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const address = new FormData(event.currentTarget).get("address");
    run(link(String(address)), linkedMessage);
  }

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(state?.service_account_email ?? "");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  }

  const url = safeHttpUrl(state?.url);

  return (
    <section className="cartao p-6" aria-labelledby={titleId}>
      <h3
        id={titleId}
        className="font-display text-lg font-semibold text-secondary"
      >
        {title}
      </h3>

      {!state ? (
        !errorMessage && (
          <p className="mt-2 text-sm text-text">Consultando o vínculo...</p>
        )
      ) : !state.configured ? (
        <p className="mt-2 text-sm text-text">
          Este servidor está sem a conta do Google que escreve no Drive.
        </p>
      ) : url ? (
        <>
          <p className="mt-1 max-w-3xl text-sm text-text">{linked(state)}</p>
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
              onClick={() => run(push(), pushedMessage)}
              className="botao-mini botao-contorno"
            >
              {busy ? "Aguarde..." : pushLabel}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => run(link(null), () => unlinkedMessage)}
              className="botao-mini botao-contorno"
            >
              Desvincular
            </button>
          </div>
        </>
      ) : (
        <form onSubmit={handleLink} className="mt-2 max-w-3xl space-y-4">
          <p className="text-sm text-text">{howToLink(state)}</p>
          <p className="flex flex-wrap items-center gap-3 text-sm">
            <span className="break-all font-medium text-secondary">
              {state.service_account_email}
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
              <span className="rotulo-campo mb-1.5">{addressLabel}</span>
              <input
                name="address"
                type="text"
                required
                maxLength={240}
                placeholder={addressPlaceholder}
                className="campo-compacto"
              />
            </label>
            <button
              type="submit"
              disabled={busy}
              className="botao botao-pequeno botao-principal"
            >
              {busy ? "Aguarde..." : linkLabel}
            </button>
          </div>
        </form>
      )}

      {feedback && (
        <p role="status" className="aviso aviso-ok mt-4">
          {feedback}
        </p>
      )}
      {state?.sharing_checked === false && (
        <p role="status" className="aviso aviso-atencao mt-4">
          Não foi possível conferir quem tem acesso no Drive. Confirme lá que o
          acesso geral está em &quot;Restrito&quot;.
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

function errorText(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Não foi possível falar com o site agora. Tente de novo.";
}
