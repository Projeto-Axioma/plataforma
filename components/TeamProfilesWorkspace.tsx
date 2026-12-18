"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import AdminTeamProfilesView from "@/components/team/AdminTeamProfilesView";
import { ROLE_LABELS } from "@/config/navigation";
import { ApiError, getCurrentSession, type AuthUser } from "@/lib/api";

export default function TeamProfilesWorkspace() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    setErrorMessage(null);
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
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <p className="font-mono text-sm text-secondary/80">Carregando...</p>
      </div>
    );
  }

  if (errorMessage || !user) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <div className="rounded-2xl border border-dados/45 bg-dados/12 p-6 text-sm text-secondary">
          <p className="font-semibold">
            {errorMessage ?? "Não foi possível carregar a sua sessão."}
          </p>
          <button
            type="button"
            onClick={loadSession}
            className="mt-4 rounded-lg bg-secondary px-4 py-2 text-xs font-semibold text-white hover:bg-primary"
          >
            Tentar novamente
          </button>
        </div>
      </div>
    );
  }

  if (user.role !== "ADM") {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <div className="rounded-2xl border border-fisica/30 bg-surface p-6 shadow-sm sm:p-8">
          <p className="font-mono text-xs uppercase tracking-widest text-fisica">
            Acesso restrito · Perfil {ROLE_LABELS[user.role]}
          </p>
          <h1 className="mt-2 font-display text-2xl font-bold text-secondary">
            Só os administradores do site editam a página Equipe
          </h1>
          <p className="mt-2 text-sm text-text/80">
            Para corrigir ou retirar o seu perfil, fale com os
            administradores do site.
          </p>
          <Link
            href="/painel"
            className="mt-5 inline-flex rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white hover:bg-primary"
          >
            ← Voltar ao seu painel
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:py-14">
      <div className="mb-8 border-b border-secondary/15 pb-6">
        <Link
          href="/painel"
          className="inline-flex items-center gap-2 font-mono text-xs font-medium text-secondary/80 transition-colors hover:text-primary"
        >
          ← Visão geral ({ROLE_LABELS[user.role]})
        </Link>
        <p className="mt-4 font-mono text-xs font-medium uppercase tracking-widest text-primary">
          Site · Página Equipe
        </p>
        <h1 className="mt-1 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
          Perfis da equipe
        </h1>
      </div>

      <AdminTeamProfilesView />
    </div>
  );
}
