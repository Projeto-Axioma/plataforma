"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import AdminEnrollmentReviewView from "@/components/enrollment/AdminEnrollmentReviewView";
import CandidateEnrollmentView from "@/components/enrollment/CandidateEnrollmentView";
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
  getMyEnrollment,
  type AuthUser,
  type EnrollmentMeResponse,
} from "@/lib/api";

// Documentos e dados pessoais da matrícula: só a coordenação (ADM) revisa; MEMBRO e
// SUPERVISOR recebem 403 da API.
const ALLOWED_ROLES = new Set(["PUBLICO", "ALUNO", "ADM"]);

export default function EnrollmentWorkspace() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [enrollment, setEnrollment] = useState<EnrollmentMeResponse | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setErrorMessage(null);
    try {
      const session = await getCurrentSession();
      setUser(session.user);
      if (session.user.role === "PUBLICO" || session.user.role === "ALUNO") {
        const myData = await getMyEnrollment();
        setEnrollment(myData);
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
          : "Não foi possível carregar o módulo de matrícula.",
      );
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  if (loading) {
    return <PainelCarregando texto="Carregando módulo de matrícula..." />;
  }

  if (errorMessage || !user) {
    return (
      <PainelAvisoSessao
        mensagem={
          errorMessage ?? "Não foi possível carregar os dados da matrícula."
        }
        aoTentar={loadWorkspace}
      />
    );
  }

  if (!ALLOWED_ROLES.has(user.role)) {
    return (
      <PainelRestrito
        papel={user.role}
        titulo="Você não possui acesso ao módulo de Matrícula"
      />
    );
  }

  const isReviewer = user.role === "ADM";

  return (
    <PainelPagina>
      <CabecalhoPainel
        papel={user.role}
        titulo="Convocação e Matrícula"
        friso={2}
      />

      {isReviewer ? (
        <AdminEnrollmentReviewView />
      ) : (
        enrollment && (
          <CandidateEnrollmentView
            enrollment={enrollment}
            onRefresh={loadWorkspace}
          />
        )
      )}
    </PainelPagina>
  );
}
