"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PORTAL_MODULES, ROLE_LABELS } from "@/config/navigation";
import { ApiError, getCurrentSession, type AuthUser } from "@/lib/api";

interface PortalModuleViewProps {
  secao: string;
}

export default function PortalModuleView({ secao }: PortalModuleViewProps) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    getCurrentSession()
      .then((session) => {
        if (active) {
          setUser(session.user);
          setLoading(false);
        }
      })
      .catch((error) => {
        if (!active) return;
        if (
          error instanceof ApiError &&
          (error.status === 401 || error.status === 403)
        ) {
          router.replace("/entrar");
          return;
        }
        setErrorMsg(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar este módulo.",
        );
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [router]);

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <p className="font-mono text-sm text-secondary/80">
          Verificando sessão...
        </p>
      </div>
    );
  }

  if (errorMsg || !user) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <div className="rounded-2xl border border-dados/45 bg-dados/12 p-6 text-sm text-secondary">
          <p className="font-semibold">
            {errorMsg ?? "Sessão não encontrada."}
          </p>
          <Link
            href="/entrar"
            className="mt-4 inline-flex rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white hover:bg-primary"
          >
            Ir para login
          </Link>
        </div>
      </div>
    );
  }

  const moduleSpec = PORTAL_MODULES[secao];

  if (!moduleSpec) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <p className="font-mono text-xs uppercase tracking-widest text-primary">
          Módulo não encontrado
        </p>
        <h1 className="mt-2 font-display text-3xl font-bold text-secondary">
          Esta seção não existe no portal
        </h1>
        <Link
          href="/painel"
          className="mt-6 inline-flex items-center gap-2 rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white hover:bg-primary"
        >
          ← Voltar ao painel
        </Link>
      </div>
    );
  }

  const isAllowed = moduleSpec.allowedRoles.includes(user.role);

  if (!isAllowed) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <div className="rounded-2xl border border-fisica/30 bg-surface p-6 shadow-sm sm:p-8">
          <p className="font-mono text-xs uppercase tracking-widest text-fisica">
            Acesso restrito · Perfil {ROLE_LABELS[user.role]}
          </p>
          <h1 className="mt-2 font-display text-2xl font-bold text-secondary sm:text-3xl">
            Você não tem permissão para acessar {moduleSpec.title}
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-text/80 sm:text-base">
            Esta área é liberada apenas para:{" "}
            <span className="font-mono text-xs text-secondary">
              {moduleSpec.allowedRoles.join(", ")}
            </span>
            .
          </p>
          <Link
            href="/painel"
            className="mt-6 inline-flex items-center gap-2 rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-primary"
          >
            ← Voltar ao seu painel
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:py-16">
      <Link
        href="/painel"
        className="inline-flex items-center gap-2 font-mono text-xs font-medium text-secondary/80 transition-colors hover:text-primary"
      >
        <span aria-hidden="true">←</span>
        Visão geral ({ROLE_LABELS[user.role]})
      </Link>

      <p className="mt-6 font-mono text-xs font-medium uppercase tracking-widest text-primary">
        {moduleSpec.phaseLabel}
      </p>
      <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
        {moduleSpec.title}
      </h1>
      <p className="mt-4 max-w-2xl text-base leading-relaxed text-text/85 sm:text-lg">
        {moduleSpec.summary}
      </p>

      <section className="mt-8 rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-7">
        <h2 className="font-display text-lg font-bold text-secondary">
          Funcionalidades previstas neste módulo
        </h2>
        <ul className="mt-4 space-y-3 border-t border-secondary/10 pt-4">
          {moduleSpec.plannedFeatures.map((feature) => (
            <li
              key={feature}
              className="flex items-start gap-3 text-sm leading-relaxed text-text/85 sm:text-base"
            >
              <span
                aria-hidden="true"
                className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary"
              />
              <span>{feature}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
