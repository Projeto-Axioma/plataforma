"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { EDITION_CONFIG } from "@/config/edition";
import {
  ApiError,
  getApiBaseUrl,
  getAuthConfig,
  requestPasswordReset,
  type AuthConfig,
} from "@/lib/api";

export default function PasswordResetRequestForm() {
  const [authConfig, setAuthConfig] = useState<AuthConfig | null>(null);
  const [email, setEmail] = useState("");
  const [requesting, setRequesting] = useState(false);
  const [requestMsg, setRequestMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getAuthConfig()
      .then((cfg) => {
        if (active) setAuthConfig(cfg);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  const institutionalDomain = (
    authConfig?.institutional_domain ?? "impatech.edu.br"
  )
    .trim()
    .toLowerCase();
  const isInstitutionalEmail =
    Boolean(institutionalDomain) &&
    email.trim().toLowerCase().endsWith(`@${institutionalDomain}`);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMsg(null);
    setRequestMsg(null);
    setRequesting(true);
    try {
      const resp = await requestPasswordReset(email);
      setRequestMsg(resp.message);
    } catch (error) {
      setErrorMsg(
        error instanceof ApiError
          ? error.message
          : "Não foi possível registrar o pedido. Tente de novo.",
      );
    } finally {
      setRequesting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
    >
      <label
        htmlFor="reset-email"
        className="block text-sm font-semibold text-secondary"
      >
        E-mail da conta
      </label>
      <div className="mt-1.5 flex flex-col gap-3 sm:flex-row">
        <input
          id="reset-email"
          name="email"
          type="email"
          required
          autoComplete="email"
          autoCapitalize="none"
          spellCheck={false}
          enterKeyHint="send"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="voce@exemplo.org"
          className="flex-1 rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3.5 py-2.5 text-base text-text placeholder:text-secondary/45 focus:border-secondary"
        />
        <button
          type="submit"
          disabled={requesting || isInstitutionalEmail}
          className="rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-60"
        >
          {requesting ? "Enviando..." : "Pedir link"}
        </button>
      </div>

      {isInstitutionalEmail && (
        <div
          role="status"
          className="mt-3 rounded-tr-[1.25rem] border border-dados/45 bg-dados/12 p-3.5 text-sm text-secondary"
        >
          <p className="font-semibold">
            Contas @{institutionalDomain} entram pelo Google.
          </p>
          <p className="mt-1 text-text">
            Não há senha cadastrada para este e-mail na plataforma.
          </p>
          <div className="mt-2.5">
            {authConfig?.google_oauth_enabled ? (
              <a
                href={`${getApiBaseUrl()}/api/v1/auth/google/start`}
                className="inline-flex items-center rounded-tl-[0.95rem] bg-secondary px-3 py-1.5 font-display font-medium text-white transition-colors hover:bg-text"
              >
                Entrar com Google institucional
              </a>
            ) : (
              <Link
                href="/entrar"
                className="inline-flex items-center rounded-tl-[0.95rem] bg-secondary px-3 py-1.5 font-display font-medium text-white transition-colors hover:bg-text"
              >
                Ir para login institucional
              </Link>
            )}
          </div>
        </div>
      )}

      {requestMsg && (
        <p role="status" className="aviso aviso-ok mt-4">
          {requestMsg}
        </p>
      )}
      {errorMsg && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMsg}
        </p>
      )}

      <p className="mt-5 text-sm leading-relaxed text-text">
        O link é enviado por uma pessoa da equipe e pode levar algumas horas.
        Se não chegar, confira a caixa de spam ou escreva para{" "}
        <a
          href={`mailto:${EDITION_CONFIG.email}`}
          className="font-semibold text-secondary underline decoration-secondary decoration-2 underline-offset-4 hover:text-text"
        >
          {EDITION_CONFIG.email}
        </a>
        .
      </p>
    </form>
  );
}
