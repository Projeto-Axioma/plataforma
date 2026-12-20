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
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-12">
        <p className="text-sm text-secondary">
          Verificando sessão...
        </p>
      </div>
    );
  }

  if (errorMsg || !user) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-12">
        <div className="rounded-tr-[2rem] border border-dados/45 bg-dados/12 p-6 text-sm text-secondary">
          <p className="font-semibold">
            {errorMsg ?? "Sessão não encontrada."}
          </p>
          <Link
            href="/entrar"
            className="mt-4 inline-flex rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text"
          >
            Ir para login
          </Link>
        </div>
      </div>
    );
  }

  const moduleSpec = Object.hasOwn(PORTAL_MODULES, secao)
    ? PORTAL_MODULES[secao]
    : undefined;

  if (!moduleSpec) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-12">
        <p className="text-sm text-secondary">
          Módulo não encontrado
        </p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-text">
          Esta seção não existe no portal
        </h1>
        <Link
          href="/painel"
          className="mt-6 inline-flex items-center gap-2 rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text"
        >
          Voltar ao painel
        </Link>
      </div>
    );
  }

  const isAllowed = moduleSpec.allowedRoles.includes(user.role);

  if (!isAllowed) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-12">
        <div className="rounded-tr-[2rem] border border-fisica/30 bg-background p-6 sm:p-8">
          <p className="text-sm text-fisica">
            Acesso restrito · Perfil {ROLE_LABELS[user.role]}
          </p>
          <h1 className="mt-2 font-display text-2xl font-semibold text-text sm:text-3xl">
            Você não tem permissão para acessar {moduleSpec.title}
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-text sm:text-base">
            Esta área é liberada apenas para:{" "}
            <span className="text-sm text-secondary">
              {moduleSpec.allowedRoles.join(", ")}
            </span>
            .
          </p>
          <Link
            href="/painel"
            className="mt-6 inline-flex items-center gap-2 rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text"
          >
            Voltar ao seu painel
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-12 lg:py-16">
      <Link
        href="/painel"
        className="inline-flex items-center gap-2 text-sm font-medium text-secondary transition-colors hover:text-text"
      >
        Visão geral ({ROLE_LABELS[user.role]})
      </Link>

      <p className="mt-6 text-sm font-medium text-secondary">
        {moduleSpec.phaseLabel}
      </p>
      <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-text sm:text-4xl">
        {moduleSpec.title}
      </h1>
      <p className="mt-4 max-w-2xl text-base leading-relaxed text-text sm:text-lg">
        {moduleSpec.summary}
      </p>

      <section className="mt-8 rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-7">
        <h2 className="font-display text-lg font-semibold text-text">
          Funcionalidades previstas neste módulo
        </h2>
        <ul className="mt-4 space-y-3 border-t border-secondary/10 pt-4">
          {moduleSpec.plannedFeatures.map((feature) => (
            <li
              key={feature}
              className="flex items-start gap-3 text-sm leading-relaxed text-text sm:text-base"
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
