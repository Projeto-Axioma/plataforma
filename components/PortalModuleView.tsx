"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Peca from "@/components/Peca";
import {
  CabecalhoPainel,
  PainelAvisoSessao,
  PainelCarregando,
  PainelPagina,
  PainelRestrito,
} from "@/components/painel/PainelUI";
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
    return <PainelCarregando texto="Verificando sessão..." />;
  }

  if (errorMsg || !user) {
    return <PainelAvisoSessao mensagem={errorMsg ?? "Sessão não encontrada."} />;
  }

  const moduleSpec = Object.hasOwn(PORTAL_MODULES, secao)
    ? PORTAL_MODULES[secao]
    : undefined;

  if (!moduleSpec) {
    return (
      <PainelPagina estreita>
        <CabecalhoPainel
          papel={user.role}
          titulo="Esta seção não existe no portal"
          descricao="Confira o endereço ou volte à visão geral do seu painel."
          friso={2}
        />
      </PainelPagina>
    );
  }

  const isAllowed = moduleSpec.allowedRoles.includes(user.role);

  if (!isAllowed) {
    return (
      <PainelRestrito
        papel={user.role}
        titulo={`Você não tem permissão para acessar ${moduleSpec.title}`}
        detalhe={`Esta área é liberada apenas para: ${moduleSpec.allowedRoles
          .map((role) => ROLE_LABELS[role])
          .join(", ")}.`}
      />
    );
  }

  return (
    <PainelPagina estreita>
      <CabecalhoPainel
        papel={user.role}
        titulo={moduleSpec.title}
        descricao={moduleSpec.summary}
        friso={1}
      />

      <section className="cartao p-6 sm:p-8">
        <h2 className="font-display text-2xl font-semibold text-text">
          Funcionalidades previstas neste módulo
        </h2>
        <ul className="mt-5 space-y-3.5">
          {moduleSpec.plannedFeatures.map((feature) => (
            <li
              key={feature}
              className="flex items-start gap-3 text-base leading-relaxed text-text"
            >
              <Peca
                forma="quarto"
                className="mt-1.5 h-3.5 w-3.5 shrink-0 text-primary"
              />
              <span>{feature}</span>
            </li>
          ))}
        </ul>
      </section>
    </PainelPagina>
  );
}
