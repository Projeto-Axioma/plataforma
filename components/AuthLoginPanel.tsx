"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  devLoginAsRole,
  getApiBaseUrl,
  getAuthConfig,
  loginWithPassword,
  type AuthConfig,
  type UserRole,
} from "@/lib/api";

const OAUTH_ERROR_MESSAGES: Record<string, string> = {
  oauth_indisponivel:
    "O login Google institucional não está disponível neste momento.",
  oauth_estado_invalido:
    "Sessão de login expirada. Tente entrar novamente pelo Google.",
  oauth_token_invalido: "Não foi possível validar o token retornado pelo Google.",
  oauth_falha_comunicacao:
    "Falha temporária na comunicação com o Google. Tente novamente.",
  dominio_nao_autorizado:
    "Use um e-mail institucional autorizado (@impatech.edu.br).",
  conta_inativa: "Sua conta está desativada. Procure a coordenação.",
  nao_autorizado:
    "Seu e-mail ainda não possui permissão interna cadastrada no Axioma.",
};

const DEV_ROLE_BUTTONS: Array<{ role: UserRole; label: string }> = [
  { role: "ADM", label: "ADM" },
  { role: "SUPERVISOR", label: "Supervisor" },
  { role: "MEMBRO", label: "Membro" },
  { role: "ALUNO", label: "Aluno" },
  { role: "PUBLICO", label: "Público" },
];

export default function AuthLoginPanel() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [apiOffline, setApiOffline] = useState(false);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [devSubmittingRole, setDevSubmittingRole] = useState<UserRole | null>(
    null,
  );
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const oauthErrorCode = searchParams.get("erro");
  const oauthErrorMessage = oauthErrorCode
    ? (OAUTH_ERROR_MESSAGES[oauthErrorCode] ??
      "Não foi possível concluir a autenticação.")
    : null;

  useEffect(() => {
    let active = true;

    async function loadInitialState() {
      try {
        const authConfig = await getAuthConfig();
        if (!active) return;
        setConfig(authConfig);
        setApiOffline(false);
      } catch {
        if (active) setApiOffline(true);
      }
    }

    loadInitialState();
    return () => {
      active = false;
    };
  }, []);

  const institutionalDomain = (config?.institutional_domain ?? "impatech.edu.br")
    .trim()
    .toLowerCase();
  const isInstitutionalEmail =
    Boolean(institutionalDomain) &&
    email.trim().toLowerCase().endsWith(`@${institutionalDomain}`);

  async function handleLoginSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);

    if (isInstitutionalEmail) {
      setErrorMessage(
        `Contas @${institutionalDomain} entram pelo botão "Entrar com Google institucional" ao lado.`,
      );
      return;
    }

    setSubmitting(true);

    try {
      await loginWithPassword({ email, password });
      router.push("/painel");
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage("Não foi possível concluir o login.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDevLogin(role: UserRole) {
    setErrorMessage(null);
    setDevSubmittingRole(role);
    try {
      await devLoginAsRole(role);
      router.push("/painel");
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage("Não foi possível autenticar em modo de desenvolvimento.");
      }
    } finally {
      setDevSubmittingRole(null);
    }
  }

  const displayedError = errorMessage ?? oauthErrorMessage;

  return (
    <div className="space-y-6">
      {apiOffline && (
        <div
          role="status"
          className="rounded-2xl border border-dados/45 bg-dados/12 px-5 py-4 text-sm text-secondary"
        >
          <p className="font-semibold">API offline neste endereço</p>
          <p className="mt-1 text-text/80">
            Em ambiente local, execute{" "}
            <code className="font-mono text-xs">docker compose up --build</code>{" "}
            para subir o banco PostgreSQL e o servidor FastAPI na porta{" "}
            <code className="font-mono text-xs">5001</code>.
          </p>
        </div>
      )}

      {displayedError && (
        <div
          role="alert"
          className="rounded-2xl border border-fisica/35 bg-fisica/10 px-5 py-3.5 text-sm font-medium text-fisica"
        >
          {displayedError}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        {/* Login institucional da equipe */}
        <section className="flex flex-col justify-between rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-7">
          <div>
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-primary">
              Login institucional
            </p>
            <h2 className="mt-2 font-display text-xl font-bold text-secondary">
              Equipe, coordenação e supervisão
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-text/80">
              Acesso com Google institucional (
              <code className="font-mono text-xs text-secondary">
                @{config?.institutional_domain ?? "impatech.edu.br"}
              </code>
              ) para gestão de turmas, chamada, notas e acompanhamento das
              edições.
            </p>
          </div>

          <div className="mt-6 border-t border-secondary/10 pt-5">
            {config?.google_oauth_enabled ? (
              <a
                href={`${getApiBaseUrl()}/api/v1/auth/google/start`}
                className="flex w-full items-center justify-center rounded-lg bg-secondary px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary"
              >
                Entrar com Google institucional
              </a>
            ) : (
              <div className="space-y-2">
                <button
                  type="button"
                  disabled
                  aria-disabled="true"
                  className="w-full cursor-not-allowed rounded-lg border border-secondary/20 bg-background px-4 py-2.5 text-sm font-semibold text-secondary/60"
                >
                  Google OAuth aguardando credenciais
                </button>
                <p className="text-xs text-secondary/70">
                  Defina <code className="font-mono">GOOGLE_OAUTH_CLIENT_ID</code>{" "}
                  e <code className="font-mono">GOOGLE_OAUTH_CLIENT_SECRET</code>{" "}
                  no ambiente da API para habilitar o botão acima.
                </p>
              </div>
            )}
          </div>
        </section>

        {/* Login de estudantes e candidatos */}
        <section className="flex flex-col justify-between rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-7">
          <div>
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-primary">
              Conta da plataforma
            </p>
            <h2 className="mt-2 font-display text-xl font-bold text-secondary">
              Estudantes e candidatos
            </h2>
            <p className="mt-1.5 text-xs text-text/75">
              Use um e-mail pessoal (contas{" "}
              <code className="font-mono text-secondary">
                @{institutionalDomain}
              </code>{" "}
              entram pelo botão do Google ao lado).
            </p>

            <form onSubmit={handleLoginSubmit} className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="login-email"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  E-mail
                </label>
                <input
                  id="login-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="voce@exemplo.org"
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
                />
                {isInstitutionalEmail && (
                  <div
                    role="status"
                    className="mt-2.5 rounded-xl border border-dados/45 bg-dados/12 p-3 text-xs text-secondary"
                  >
                    <p className="font-semibold">
                      Este e-mail é institucional (@{institutionalDomain}).
                    </p>
                    <p className="mt-1 text-text/80">
                      Não digite senha aqui — entre usando o botão do Google
                      institucional.
                    </p>
                    {config?.google_oauth_enabled && (
                      <a
                        href={`${getApiBaseUrl()}/api/v1/auth/google/start`}
                        className="mt-2.5 inline-flex items-center rounded-lg bg-secondary px-3 py-1.5 font-semibold text-white transition-colors hover:bg-primary"
                      >
                        Entrar com Google institucional
                      </a>
                    )}
                  </div>
                )}
              </div>

              <div>
                <label
                  htmlFor="login-password"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  Senha
                </label>
                <input
                  id="login-password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Sua senha"
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text placeholder:text-secondary/45 focus:border-primary"
                />
              </div>

              <button
                type="submit"
                disabled={submitting || apiOffline || isInstitutionalEmail}
                className="w-full rounded-lg bg-secondary px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary disabled:cursor-not-allowed disabled:opacity-60"
              >
                {submitting ? "Entrando..." : "Entrar na plataforma"}
              </button>
            </form>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-secondary/10 pt-4 text-xs">
            <Link
              href="/cadastro"
              className="font-semibold text-secondary underline decoration-primary decoration-2 underline-offset-4 hover:text-primary"
            >
              Criar conta
            </Link>
            <Link
              href="/recuperar-senha"
              className="text-secondary/80 underline decoration-secondary/30 underline-offset-4 hover:text-primary"
            >
              Esqueci minha senha
            </Link>
          </div>
        </section>
      </div>

      {/* Painel visível exclusivamente quando DEV_AUTH_BYPASS=true em development */}
      {config?.dev_auth_bypass && (
        <section
          aria-label="Acesso rápido de desenvolvimento"
          className="rounded-2xl border border-dados/45 bg-dados/12 p-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-mono text-xs font-semibold uppercase tracking-wider text-secondary">
                Acesso rápido de desenvolvimento
              </p>
              <p className="mt-1 text-xs text-text/80">
                Disponível apenas em <code className="font-mono">development</code>{" "}
                com <code className="font-mono">DEV_AUTH_BYPASS=true</code> para
                testar os 5 perfis no Docker local.
              </p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {DEV_ROLE_BUTTONS.map((item) => (
              <button
                key={item.role}
                type="button"
                disabled={devSubmittingRole !== null}
                onClick={() => handleDevLogin(item.role)}
                className="rounded-lg border border-secondary/25 bg-surface px-3.5 py-2 font-mono text-xs font-semibold text-secondary transition-colors hover:border-primary hover:bg-white disabled:opacity-60"
              >
                {devSubmittingRole === item.role
                  ? `Entrando (${item.label})...`
                  : `Entrar como ${item.label}`}
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
