"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ApiError,
  issuePasswordResetLink,
  type PasswordResetLink,
  type WaitingPasswordReset,
} from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";
import { mailtoUrl, passwordResetMessage } from "@/lib/password-reset";

interface PasswordResetsPanelProps {
  /** Pedidos à espera; `null` se a consulta falhou. */
  requests: WaitingPasswordReset[] | null;
  /** O link desta conta foi gerado: o pedido dela sai da lista. */
  onIssued: (email: string) => void;
}

/** Senhas esquecidas: o ADM gera o link e manda para o e-mail da conta. */
export default function PasswordResetsPanel({
  requests,
  onIssued,
}: PasswordResetsPanelProps) {
  const readyRef = useRef<HTMLDivElement>(null);
  const [busyEmail, setBusyEmail] = useState<string | null>(null);
  const [link, setLink] = useState<PasswordResetLink | null>(null);
  const [copied, setCopied] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // O botão usado some com o pedido: leva o foco para a mensagem que apareceu.
  useEffect(() => {
    if (link) readyRef.current?.focus();
  }, [link]);

  async function issue(email: string): Promise<boolean> {
    setBusyEmail(email);
    setErrorMessage(null);
    setCopied(false);
    setLink(null);
    try {
      const issued = await issuePasswordResetLink(email);
      setLink(issued);
      onIssued(issued.email);
      return true;
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível gerar o link agora. Tente de novo.",
      );
      return false;
    } finally {
      setBusyEmail(null);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const email = String(new FormData(form).get("email")).trim();
    if (await issue(email)) form.reset();
  }

  const message = link && passwordResetMessage(link, window.location.origin);

  async function handleCopy() {
    if (!message) return;
    try {
      await navigator.clipboard.writeText(message.body);
      setCopied(true);
    } catch {
      setErrorMessage(
        "O navegador não deixou copiar. Selecione a mensagem e copie à mão.",
      );
    }
  }

  return (
    <section
      id="senhas-esquecidas"
      aria-labelledby="titulo-senhas"
      className="cartao mt-10 scroll-mt-28 p-6 sm:p-8"
    >
      <h2
        id="titulo-senhas"
        className="font-display text-2xl font-semibold text-text"
      >
        Senhas esquecidas
      </h2>
      <p className="mt-2 max-w-3xl text-base leading-relaxed text-text">
        Quem esquece a senha pede um link no site, e o pedido aparece aqui. Gere
        o link e mande só para o e-mail da conta: quem recebe a mensagem prova
        que a conta é sua.
      </p>

      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-5">
          {errorMessage}
        </p>
      )}

      {link && message && (
        <div
          ref={readyRef}
          tabIndex={-1}
          role="group"
          aria-labelledby="titulo-link-pronto"
          className="cartao-item mt-5 p-4 sm:p-5"
        >
          <h3
            id="titulo-link-pronto"
            className="font-display text-lg font-semibold text-secondary [overflow-wrap:anywhere]"
          >
            Mensagem para {link.email}
          </h3>
          <p className="mt-3 max-w-3xl whitespace-pre-line border-l-2 border-secondary/30 pl-4 text-[0.9375rem] leading-relaxed text-text [overflow-wrap:anywhere]">
            {message.body}
          </p>
          <div className="mt-5 flex flex-wrap items-center gap-2">
            <a
              href={mailtoUrl(link.email, message)}
              className="botao-mini botao-principal"
            >
              Abrir no e-mail
            </a>
            <button
              type="button"
              onClick={handleCopy}
              className="botao-mini botao-contorno"
            >
              {copied ? "Mensagem copiada" : "Copiar mensagem"}
            </button>
          </div>
          <p className="mt-3 text-sm text-text">
            O site não mostra este link de novo. Se ele se perder, gere outro: o
            anterior deixa de valer.
          </p>
        </div>
      )}

      {requests === null ? (
        <p className="mt-5 text-base text-text">
          Não foi possível consultar os pedidos. Recarregue a página.
        </p>
      ) : requests.length === 0 ? (
        <p className="mt-5 text-base text-text">Nenhum pedido à espera.</p>
      ) : (
        <ul className="mt-5 space-y-3">
          {requests.map((request) => (
            <li
              key={request.email}
              className="cartao-item flex flex-wrap items-center justify-between gap-x-6 gap-y-3 p-4"
            >
              <div className="min-w-0 [overflow-wrap:anywhere]">
                <p className="font-medium text-text">{request.full_name}</p>
                <p className="text-[0.9375rem] text-text">{request.email}</p>
                <p className="text-sm text-secondary">
                  Pedido em {dateTimeText(request.requested_at)}
                </p>
              </div>
              <button
                type="button"
                disabled={busyEmail !== null}
                onClick={() => issue(request.email)}
                aria-label={`Gerar link para ${request.full_name}`}
                className="botao-mini botao-principal"
              >
                {busyEmail === request.email ? "Gerando..." : "Gerar link"}
              </button>
            </li>
          ))}
        </ul>
      )}

      <form
        onSubmit={handleSubmit}
        className="mt-6 border-t border-secondary/15 pt-5"
      >
        <div className="flex max-w-2xl flex-wrap items-end gap-3">
          <label className="min-w-0 flex-1 basis-72">
            <span className="rotulo-campo mb-1.5">
              Pediram ajuda por outro meio? Informe o e-mail da conta
            </span>
            <input
              name="email"
              type="email"
              required
              autoComplete="off"
              className="campo-compacto"
            />
          </label>
          <button
            type="submit"
            disabled={busyEmail !== null}
            className="botao botao-pequeno botao-contorno"
          >
            Gerar link
          </button>
        </div>
      </form>
    </section>
  );
}
