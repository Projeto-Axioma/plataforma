"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import AdminSelectionView from "@/components/selection/AdminSelectionView";
import CandidateSelectionView from "@/components/selection/CandidateSelectionView";
import {
  CabecalhoPainel,
  PainelAvisoSessao,
  PainelCarregando,
  PainelPagina,
  PainelRestrito,
} from "@/components/painel/PainelUI";
import {
  ApiError,
  getCurrentSelection,
  getCurrentSession,
  getMyApplication,
  type ApplicationPublic,
  type AuthUser,
  type SelectionCurrentResponse,
} from "@/lib/api";

const ALLOWED_ROLES = new Set(["PUBLICO", "ALUNO", "ADM", "SUPERVISOR"]);

export default function SelectionWorkspace() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [selection, setSelection] = useState<SelectionCurrentResponse | null>(
    null,
  );
  const [application, setApplication] = useState<ApplicationPublic | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setErrorMessage(null);
    try {
      const session = await getCurrentSession();
      setUser(session.user);
      const current = await getCurrentSelection();
      setSelection(current);

      if (session.user.role === "PUBLICO" || session.user.role === "ALUNO") {
        const myApp = await getMyApplication();
        setApplication(myApp.application);
      }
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
          : "Não foi possível carregar o módulo de seleção.",
      );
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  if (loading) {
    return <PainelCarregando texto="Carregando processo seletivo..." />;
  }

  if (errorMessage || !user || !selection) {
    return (
      <PainelAvisoSessao
        mensagem={errorMessage ?? "Não foi possível carregar os dados da seleção."}
        aoTentar={loadWorkspace}
      />
    );
  }

  if (!ALLOWED_ROLES.has(user.role)) {
    return (
      <PainelRestrito
        papel={user.role}
        titulo="Você não possui acesso ao módulo de Seleção"
      />
    );
  }

  const isManager = user.role === "ADM" || user.role === "SUPERVISOR";

  return (
    <PainelPagina>
      <CabecalhoPainel
        papel={user.role}
        titulo="Processo Seletivo e Prova Online"
        descricao={selection.edition.title}
        friso={1}
      />

      {isManager ? (
        <AdminSelectionView
          user={user}
          selection={selection}
          onEditionUpdated={loadWorkspace}
        />
      ) : (
        <CandidateSelectionView
          selection={selection}
          accountEmail={user.email}
          application={application}
          onApplicationChange={setApplication}
          onRefreshApplication={loadWorkspace}
        />
      )}
    </PainelPagina>
  );
}
