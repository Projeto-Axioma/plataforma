"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import AdminTeamProfilesView from "@/components/team/AdminTeamProfilesView";
import {
  CabecalhoPainel,
  PainelAvisoSessao,
  PainelCarregando,
  PainelPagina,
  PainelRestrito,
} from "@/components/painel/PainelUI";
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
    return <PainelCarregando texto="Carregando perfis da equipe..." />;
  }

  if (errorMessage || !user) {
    return (
      <PainelAvisoSessao
        mensagem={errorMessage ?? "Não foi possível carregar a sua sessão."}
        aoTentar={loadSession}
      />
    );
  }

  if (user.role !== "ADM") {
    return (
      <PainelRestrito
        papel={user.role}
        titulo="Só os administradores do site editam a página Equipe"
        detalhe="Para corrigir ou retirar o seu perfil, fale com os administradores do site."
      />
    );
  }

  return (
    <PainelPagina>
      <CabecalhoPainel
        papel={user.role}
        titulo="Perfis da equipe"
        friso={0}
        direita={
          <Link href="/equipe" className="link-texto text-base">
            Ver a página pública da equipe
          </Link>
        }
      />

      <AdminTeamProfilesView />
    </PainelPagina>
  );
}
