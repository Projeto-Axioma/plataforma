"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  getApiBaseUrl,
  getAuthConfig,
  registerAccount,
  type AuthConfig,
} from "@/lib/api";

export default function RegisterForm() {
  const router = useRouter();
  const [authConfig, setAuthConfig] = useState<AuthConfig | null>(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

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
    setErrorMessage(null);

    if (isInstitutionalEmail) {
      setErrorMessage(
        `E-mails institucionais (@${institutionalDomain}) são exclusivos da equipe. Entre pelo botão do Google institucional.`,
      );
      return;
    }

    if (password.length < 8) {
      setErrorMessage("A senha precisa ter pelo menos 8 caracteres.");
      return;
    }
    if (password !== confirmPassword) {
      setErrorMessage("As senhas digitadas não coincidem.");
      return;
    }

    setSubmitting(true);
    try {
      await registerAccount({ full_name: fullName, email, password });
      router.push("/painel");
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage("Não foi possível concluir o cadastro.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-8"
    >
      {errorMessage && (
        <div
          role="alert"
          className="mb-5 rounded-xl border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      <div className="space-y-4">
        <div>
          <label
            htmlFor="register-name"
            className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
          >
            Nome completo
          </label>
          <input
            id="register-name"
            type="text"
            required
            minLength={2}
            maxLength={180}
            autoComplete="name"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            placeholder="Seu nome completo"
            className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
          />
        </div>

        <div>
          <label
            htmlFor="register-email"
            className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
          >
            E-mail
          </label>
          <input
            id="register-email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="voce@exemplo.org"
            className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
          />
          <p className="mt-1.5 text-xs text-secondary/75">
            Use um e-mail pessoal. Equipe do IMPA Tech (
            <code className="font-mono">@{institutionalDomain}</code>) entra pelo
            Google institucional.
          </p>
          {isInstitutionalEmail && (
            <div
              role="alert"
              className="mt-3 rounded-xl border border-dados/45 bg-dados/12 p-4 text-sm text-secondary"
            >
              <p className="font-semibold">
                E-mail institucional detectado (@{institutionalDomain})
              </p>
              <p className="mt-1 text-xs leading-relaxed text-text/80">
                Contas da equipe não devem fazer cadastro de candidato aqui, pois
                isso cria um perfil de participante comum. Use o acesso direto
                com sua conta Google do IMPA Tech.
              </p>
              <div className="mt-3">
                {authConfig?.google_oauth_enabled ? (
                  <a
                    href={`${getApiBaseUrl()}/api/v1/auth/google/start`}
                    className="inline-flex items-center rounded-lg bg-secondary px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-primary"
                  >
                    Entrar com Google institucional
                  </a>
                ) : (
                  <Link
                    href="/entrar"
                    className="inline-flex items-center rounded-lg bg-secondary px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-primary"
                  >
                    Ir para o login institucional
                  </Link>
                )}
              </div>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="register-password"
              className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
            >
              Senha (mín. 8 caracteres)
            </label>
            <input
              id="register-password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="••••••••"
              className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
            />
          </div>

          <div>
            <label
              htmlFor="register-password-confirm"
              className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
            >
              Confirmar senha
            </label>
            <input
              id="register-password-confirm"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              placeholder="••••••••"
              className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
            />
          </div>
        </div>
      </div>

      <button
        type="submit"
        disabled={submitting || isInstitutionalEmail}
        className="mt-6 w-full rounded-lg bg-secondary px-5 py-3 text-sm font-semibold text-white transition-colors hover:bg-primary disabled:cursor-not-allowed disabled:opacity-60"
      >
        {submitting ? "Criando conta..." : "Criar conta e entrar"}
      </button>

      <p className="mt-5 text-center text-xs text-text/75">
        Já tem conta?{" "}
        <Link
          href="/entrar"
          className="font-semibold text-secondary underline decoration-primary decoration-2 underline-offset-4 hover:text-primary"
        >
          Entrar na plataforma
        </Link>
      </p>
    </form>
  );
}
