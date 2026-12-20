"use client";

import { useRouter } from "next/navigation";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import {
  CabecalhoPainel,
  PainelAvisoSessao,
  PainelCarregando,
  PainelPagina,
  PainelRestrito,
} from "@/components/painel/PainelUI";
import {
  ApiError,
  getCurrentSession,
  type AuthUser,
  type UserRole,
} from "@/lib/api";

interface PortalRoleGateProps {
  allowedRoles: UserRole[];
  loadingLabel: string;
  /** Variante do friso de peças acima do título. */
  friso?: number;
  title: string;
  subtitle?: string;
  deniedHeading: string;
  headerRight?: ReactNode;
  children: (user: AuthUser) => ReactNode;
}

export default function PortalRoleGate({
  allowedRoles,
  loadingLabel,
  friso = 0,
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
    return <PainelCarregando texto={loadingLabel} />;
  }

  if (errorMessage || !user) {
    return (
      <PainelAvisoSessao
        mensagem={errorMessage ?? "Não foi possível carregar a sua sessão."}
        aoTentar={loadSession}
      />
    );
  }

  if (!allowedRoles.includes(user.role)) {
    return <PainelRestrito papel={user.role} titulo={deniedHeading} />;
  }

  return (
    <PainelPagina>
      <CabecalhoPainel
        papel={user.role}
        titulo={title}
        descricao={subtitle}
        direita={headerRight}
        friso={friso}
      />

      {children(user)}
    </PainelPagina>
  );
}
