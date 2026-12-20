"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import PasswordInput from "@/components/PasswordInput";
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
        `Contas institucionais (@${institutionalDomain}) entram pelo Google e não usam senha cadastrada aqui.`,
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
          className="rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMsg}
        </div>
      )}

      {confirmMsg ? (
        <div className="rounded-tr-[2rem] border border-computacao/35 bg-computacao/10 p-6">
          <p className="font-display text-lg font-semibold text-text">
            {confirmMsg}
          </p>
          <p className="mt-2 text-sm text-text">
            Você já pode entrar normalmente com sua nova senha.
          </p>
          <Link
            href="/entrar"
            className="mt-4 inline-flex items-center gap-2 rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text"
          >
            Ir para o login
          </Link>
        </div>
      ) : (
        <>
          <form
            onSubmit={handleRequestSubmit}
            className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
          >
            <p className="text-sm font-medium text-secondary">
              Passo 1 · Pedir código
            </p>
            <h2 className="mt-1 font-display text-lg font-semibold text-text">
              Informe o e-mail da conta
            </h2>

            <div className="mt-4 flex flex-col gap-3 sm:flex-row">
              <input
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
                aria-label="E-mail da conta"
                className="flex-1 rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3.5 py-2.5 text-base text-text placeholder:text-secondary/45 focus:border-secondary"
              />
              <button
                type="submit"
                disabled={requesting || isInstitutionalEmail}
                className="rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-60"
              >
                {requesting ? "Enviando..." : "Enviar código"}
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
              <p className="mt-3 text-sm leading-relaxed text-secondary">
                {requestMsg}
              </p>
            )}

            {devToken && (
              <div className="mt-4 rounded-tr-[1.25rem] border border-dados/45 bg-dados/12 p-4 text-sm">
                <p className="font-semibold text-secondary">
                  Modo dev — token gerado para teste local:
                </p>
                <p className="mt-1 break-all text-text">{devToken}</p>
                <button
                  type="button"
                  onClick={() => setToken(devToken)}
                  className="mt-2.5 rounded-tr-[0.6rem] border border-secondary/25 bg-background px-3 py-1 font-semibold text-secondary hover:border-secondary"
                >
                  Preencher no Passo 2
                </button>
              </div>
            )}
          </form>

          <form
            onSubmit={handleConfirmSubmit}
            className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
          >
            <p className="text-sm font-medium text-secondary">
              Passo 2 · Definir nova senha
            </p>
            <h2 className="mt-1 font-display text-lg font-semibold text-text">
              Código de recuperação e nova senha
            </h2>

            <div className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="reset-token"
                  className="block text-sm font-semibold text-secondary"
                >
                  Código de recuperação
                </label>
                <input
                  id="reset-token"
                  name="token"
                  type="text"
                  required
                  autoComplete="one-time-code"
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  enterKeyHint="next"
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  placeholder="Cole o código recebido"
                  className="mt-1.5 w-full rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3.5 py-2.5 text-base text-text placeholder:text-secondary/45 focus:border-secondary"
                />
              </div>

              <div>
                <label
                  htmlFor="reset-new-password"
                  className="block text-sm font-semibold text-secondary"
                >
                  Nova senha (mín. 8 caracteres)
                </label>
                <PasswordInput
                  id="reset-new-password"
                  name="new-password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  enterKeyHint="done"
                  value={newPassword}
                  onChange={setNewPassword}
                  placeholder="••••••••"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={confirming}
              className="mt-5 w-full rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:opacity-60"
            >
              {confirming ? "Salvando..." : "Atualizar senha"}
            </button>
          </form>
        </>
      )}
    </div>
  );
}
