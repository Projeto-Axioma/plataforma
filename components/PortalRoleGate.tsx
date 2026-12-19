"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import { ROLE_LABELS } from "@/config/navigation";
import {
  ApiError,
  getCurrentSession,
  type AuthUser,
  type UserRole,
} from "@/lib/api";

interface PortalRoleGateProps {
  allowedRoles: UserRole[];
  loadingLabel: string;
  eyebrow: string;
  title: string;
  subtitle?: string;
  deniedHeading: string;
  headerRight?: ReactNode;
  children: (user: AuthUser) => ReactNode;
}

export default function PortalRoleGate({
  allowedRoles,
  loadingLabel,
  eyebrow,
  title,
  subtitle,
  deniedHeading,
  headerRight,
  children,
}: PortalRoleGateProps) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    setErrorMessage(null);
    setLoading(true);
    try {
      const session = await getCurrentSession();
      setUser(session.user);
    } catch (error) {
      if (
        error instanceof ApiError &&
        (error.status === 401 || error.status === 403)
      ) {
        router.replace("/entrar");
        return;
      }
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar a sua sessão.",
      );
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  if (loading) {
    return (
      <div className="mx-auto max-w-pagina px-4 py-16 sm:px-6 lg:px-12">
        <p className="text-sm text-secondary">{loadingLabel}</p>
      </div>
    );
  }

  if (errorMessage || !user) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-12">
        <div className="rounded-tr-[2rem] border border-dados/45 bg-dados/12 p-6 text-sm text-secondary">
          <p className="font-semibold">
            {errorMessage ?? "Não foi possível carregar a sua sessão."}
          </p>
          <button
            type="button"
            onClick={loadSession}
            className="mt-4 rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text"
          >
            Tentar novamente
          </button>
        </div>
      </div>
    );
  }

  if (!allowedRoles.includes(user.role)) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-12">
        <div className="rounded-tr-[2rem] border border-fisica/30 bg-background p-6 sm:p-8">
          <p className="text-sm text-fisica">
            Acesso restrito · Perfil {ROLE_LABELS[user.role]}
          </p>
          <h1 className="mt-2 font-display text-2xl font-semibold text-text">
            {deniedHeading}
          </h1>
          <Link
            href="/painel"
            className="mt-5 inline-flex rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text"
          >
            Voltar ao seu painel
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-pagina px-4 py-12 sm:px-6 lg:px-12 lg:py-14">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-secondary/15 pb-6">
        <div>
          <Link
            href="/painel"
            className="inline-flex items-center gap-2 text-sm font-medium text-secondary transition-colors hover:text-text"
          >
            Visão geral ({ROLE_LABELS[user.role]})
          </Link>
          <p className="mt-4 text-sm font-medium text-secondary">{eyebrow}</p>
          <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight text-text sm:text-4xl">
            {title}
          </h1>
          {subtitle ? (
            <p className="mt-2 max-w-2xl text-sm text-secondary">{subtitle}</p>
          ) : null}
        </div>
        {headerRight}
      </div>

      {children(user)}
    </div>
  );
}
