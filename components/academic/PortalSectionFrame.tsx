"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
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

interface PortalSectionFrameProps {
  allowedRoles: UserRole[];
  /** Variante do friso de peças acima do título. */
  friso?: number;
  title: string;
  subtitle: string;
  /** Página de onde esta saiu, em telas de um item só. */
  parent?: { href: string; texto: string };
  children: (user: AuthUser) => ReactNode;
}

export default function PortalSectionFrame({
  allowedRoles,
  friso = 0,
  title,
  subtitle,
  parent,
  children,
}: PortalSectionFrameProps) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    getCurrentSession()
      .then((session) => {
        if (!active) return;
        setUser(session.user);
        setLoading(false);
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
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar sua sessão.",
        );
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [router]);

  if (loading) {
    return <PainelCarregando texto="Carregando módulo acadêmico..." />;
  }

  if (errorMessage || !user) {
    return (
      <PainelAvisoSessao mensagem={errorMessage ?? "Sessão não encontrada."} />
    );
  }

  if (!allowedRoles.includes(user.role)) {
    return (
      <PainelRestrito
        papel={user.role}
        titulo={`Você não possui acesso a ${title}`}
      />
    );
  }

  return (
    <PainelPagina>
      <CabecalhoPainel
        papel={user.role}
        acima={parent}
        titulo={title}
        descricao={subtitle}
        friso={friso}
      />

      {children(user)}
    </PainelPagina>
  );
}
