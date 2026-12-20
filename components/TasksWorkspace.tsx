"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import TeamTasksAndHoursView from "@/components/operations/TeamTasksAndHoursView";
import {
  CabecalhoPainel,
  PainelAvisoSessao,
  PainelCarregando,
  PainelPagina,
  PainelRestrito,
} from "@/components/painel/PainelUI";
import { ApiError, getCurrentSession, type AuthUser } from "@/lib/api";

const ALLOWED_ROLES = new Set(["ADM", "MEMBRO", "SUPERVISOR"]);

export default function TasksWorkspace() {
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
    return <PainelCarregando texto="Carregando tarefas e horas de extensão..." />;
  }

  if (errorMessage || !user) {
    return (
      <PainelAvisoSessao
        mensagem={errorMessage ?? "Não foi possível carregar a sua sessão."}
        aoTentar={loadSession}
      />
    );
  }

  if (!ALLOWED_ROLES.has(user.role)) {
    return (
      <PainelRestrito
        papel={user.role}
        titulo="Apenas a equipe, coordenação e supervisão acessam Tarefas e Horas"
      />
    );
  }

  return (
    <PainelPagina>
      <CabecalhoPainel
        papel={user.role}
        titulo="Tarefas e Horas de Extensão"
        friso={3}
      />

      <TeamTasksAndHoursView currentUser={user} />
    </PainelPagina>
  );
}
