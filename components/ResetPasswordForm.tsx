"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  confirmPasswordReset,
  getApiBaseUrl,
  getAuthConfig,
  requestPasswordReset,
  type AuthConfig,
} from "@/lib/api";

export default function ResetPasswordForm() {
  const [authConfig, setAuthConfig] = useState<AuthConfig | null>(null);
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const [requestMsg, setRequestMsg] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);
  const [confirmMsg, setConfirmMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [requesting, setRequesting] = useState(false);
  const [confirming, setConfirming] = useState(false);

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

  async function handleRequestSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMsg(null);
    setRequestMsg(null);
    setDevToken(null);

    if (isInstitutionalEmail) {
      setErrorMsg(
        `Contas institucionais (@${institutionalDomain}) entram pelo Google e não usam recuperação de senha local.`,
      );
      return;
    }

    setRequesting(true);

    try {
      const resp = await requestPasswordReset(email);
      setRequestMsg(resp.message);
      if (resp.dev_reset_token) {
        setDevToken(resp.dev_reset_token);
      }
    } catch (error) {
      setErrorMsg(
        error instanceof ApiError
          ? error.message
          : "Erro ao solicitar recuperação.",
      );
    } finally {
      setRequesting(false);
    }
  }

  async function handleConfirmSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMsg(null);
    setConfirmMsg(null);
    setConfirming(true);

    try {
      const resp = await confirmPasswordReset({
        token: token.trim(),
        new_password: newPassword,
      });
      setConfirmMsg(resp.message);
      setToken("");
      setNewPassword("");
    } catch (error) {
      setErrorMsg(
        error instanceof ApiError
          ? error.message
          : "Não foi possível redefinir a senha.",
      );
    } finally {
      setConfirming(false);
    }
  }

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div
          role="alert"
          className="rounded-xl border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMsg}
        </div>
      )}

      {confirmMsg ? (
        <div className="rounded-2xl border border-computacao/35 bg-computacao/10 p-6">
          <p className="font-display text-lg font-bold text-secondary">
            {confirmMsg}
          </p>
          <p className="mt-2 text-sm text-text/80">
            Você já pode entrar normalmente com sua nova senha.
          </p>
          <Link
            href="/entrar"
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white hover:bg-primary"
          >
            Ir para o login
            <span aria-hidden="true">→</span>
          </Link>
        </div>
      ) : (
        <>
          <form
            onSubmit={handleRequestSubmit}
            className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm"
          >
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-primary">
              Passo 1 · Solicitar token
            </p>
            <h2 className="mt-1 font-display text-lg font-bold text-secondary">
              Informe o e-mail da conta
            </h2>

            <div className="mt-4 flex flex-col gap-3 sm:flex-row">
              <input
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="voce@exemplo.org"
                aria-label="E-mail da conta"
                className="flex-1 rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
              />
              <button
                type="submit"
                disabled={requesting || isInstitutionalEmail}
                className="rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary disabled:cursor-not-allowed disabled:opacity-60"
              >
                {requesting ? "Enviando..." : "Solicitar"}
              </button>
            </div>

            {isInstitutionalEmail && (
              <div
                role="status"
                className="mt-3 rounded-xl border border-dados/45 bg-dados/12 p-3.5 text-xs text-secondary"
              >
                <p className="font-semibold">
                  Contas @{institutionalDomain} usam autenticação via Google.
                </p>
                <p className="mt-1 text-text/80">
                  Não há senha local cadastrada para este e-mail na plataforma.
                </p>
                <div className="mt-2.5">
                  {authConfig?.google_oauth_enabled ? (
                    <a
                      href={`${getApiBaseUrl()}/api/v1/auth/google/start`}
                      className="inline-flex items-center rounded-lg bg-secondary px-3 py-1.5 font-semibold text-white transition-colors hover:bg-primary"
                    >
                      Entrar com Google institucional
                    </a>
                  ) : (
                    <Link
                      href="/entrar"
                      className="inline-flex items-center rounded-lg bg-secondary px-3 py-1.5 font-semibold text-white transition-colors hover:bg-primary"
                    >
                      Ir para login institucional
                    </Link>
                  )}
                </div>
              </div>
            )}

            {requestMsg && (
              <p className="mt-3 text-xs leading-relaxed text-secondary">
                {requestMsg}
              </p>
            )}

            {devToken && (
              <div className="mt-4 rounded-xl border border-dados/45 bg-dados/12 p-4 text-xs">
                <p className="font-mono font-semibold text-secondary">
                  Modo dev — token gerado para teste local:
                </p>
                <p className="mt-1 break-all font-mono text-text">{devToken}</p>
                <button
                  type="button"
                  onClick={() => setToken(devToken)}
                  className="mt-2.5 rounded-md border border-secondary/25 bg-surface px-3 py-1 font-semibold text-secondary hover:border-primary"
                >
                  Preencher no Passo 2
                </button>
              </div>
            )}
          </form>

          <form
            onSubmit={handleConfirmSubmit}
            className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm"
          >
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-primary">
              Passo 2 · Definir nova senha
            </p>
            <h2 className="mt-1 font-display text-lg font-bold text-secondary">
              Token de recuperação e nova senha
            </h2>

            <div className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="reset-token"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  Token de recuperação
                </label>
                <input
                  id="reset-token"
                  type="text"
                  required
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  placeholder="Cole o token recebido"
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 font-mono text-sm text-text placeholder:text-secondary/45 focus:border-primary"
                />
              </div>

              <div>
                <label
                  htmlFor="reset-new-password"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  Nova senha (mín. 8 caracteres)
                </label>
                <input
                  id="reset-new-password"
                  type="password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  placeholder="••••••••"
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={confirming}
              className="mt-5 w-full rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary disabled:opacity-60"
            >
              {confirming ? "Salvando..." : "Atualizar senha"}
            </button>
          </form>
        </>
      )}
    </div>
  );
}
