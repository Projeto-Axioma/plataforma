"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  getCurrentSession,
  listAdminUsers,
  listEditions,
  logoutSession,
  updateAdminUser,
  type AdminUserItem,
  type AuthUser,
  type EditionPublic,
  type UserRole,
} from "@/lib/api";

const ALL_ROLES: UserRole[] = [
  "ADM",
  "SUPERVISOR",
  "MEMBRO",
  "ALUNO",
  "PUBLICO",
];

const ROLE_DESCRIPTION: Record<
  UserRole,
  {
    title: string;
    summary: string;
    nextModules: string[];
    actions: Array<{ label: string; href: string }>;
  }
> = {
  ADM: {
    title: "Administração da Plataforma",
    summary:
      "Gerencia perfis RBAC, contas, processo seletivo, turmas, notas, indicadores estatísticos, auditoria e chaves MCP do ecossistema.",
    nextModules: [
      "Fase 3 concluída (Blocos 3A, 3B e 3C ativos): tarefas, horas de extensão, dashboard estatístico, auditoria e servidor axioma-mcp.",
      "Blocos 2B e 2C ativos: seleção, matrículas, presença QR, notas, Sheets e perfis da equipe.",
    ],
    actions: [
      { label: "Dashboard Estatístico", href: "/painel/dashboard" },
      { label: "Auditoria e Chaves MCP", href: "/painel/auditoria" },
      { label: "Gerenciar Seleção 2027.1", href: "/painel/selecao" },
      { label: "Revisar Matrículas", href: "/painel/matricula" },
      { label: "Turmas e Presença", href: "/painel/turmas" },
      { label: "Tarefas e Horas", href: "/painel/tarefas" },
      { label: "Perfis da Equipe", href: "/painel/equipe" },
      { label: "Lançamento de Notas", href: "/painel/notas" },
    ],
  },
  SUPERVISOR: {
    title: "Supervisão Acadêmica",
    summary:
      "Consulta consolidada ao andamento das edições, turmas, frequência, desempenho geral, indicadores estatísticos e integração MCP em leitura.",
    nextModules: [
      "Fase 3 concluída: dashboard estatístico, acompanhamento de tarefas/horas e chaves de API em modo somente leitura para axioma-mcp.",
      "Blocos 2B e 2C ativos: acompanhamento em leitura das inscrições e turmas.",
    ],
    actions: [
      { label: "Dashboard Estatístico", href: "/painel/dashboard" },
      { label: "Chaves de API / MCP", href: "/painel/chaves" },
      { label: "Acompanhar Seleção 2027.1", href: "/painel/selecao" },
      { label: "Consultar Turmas", href: "/painel/turmas" },
    ],
  },
  MEMBRO: {
    title: "Equipe e Docentes do Axioma",
    summary:
      "Operação diária das matrículas, turmas, chamada rápida com QR, notas, tarefas, horas de extensão e chaves MCP.",
    nextModules: [
      "Fase 3 ativa: quadro de tarefas, registro de horas de extensão e emissão de chaves pessoais para o servidor axioma-mcp.",
      "Bloco 2C ativo: chamada 1-toque + QR Code rotativo, notas por questão, sync com Sheets e alerta de 2 faltas.",
    ],
    actions: [
      { label: "Abrir Chamada", href: "/painel/chamada" },
      { label: "Lançar Notas & Sheets", href: "/painel/notas" },
      { label: "Tarefas e Horas", href: "/painel/tarefas" },
      { label: "Chaves de API / MCP", href: "/painel/chaves" },
      { label: "Gerir Turmas", href: "/painel/turmas" },
      { label: "Revisar Matrículas", href: "/painel/matricula" },
    ],
  },
  ALUNO: {
    title: "Área do Aluno",
    summary:
      "Acompanhamento individual de frequência (régua 75%), boletim detalhado e materiais da turma.",
    nextModules: [
      "Bloco 2C ativo: check-in por QR aos sábados, notas detalhadas e materiais liberados.",
      "Escolha opcional para exibir ou omitir sua nota média no certificado final.",
    ],
    actions: [
      { label: "Check-in QR & Frequência", href: "/painel/presenca" },
      { label: "Boletim & Certificado", href: "/painel/notas" },
      { label: "Materiais da Turma", href: "/painel/materiais" },
      { label: "Ver minha Matrícula", href: "/painel/matricula" },
    ],
  },
  PUBLICO: {
    title: "Conta de Candidato / Visitante",
    summary:
      "Pronta para inscrição no processo seletivo 2027.1, prova on-line e envio de matrícula.",
    nextModules: [
      "Bloco 2B ativo: inscrição na Chamada 2027.1 (incluindo 1ª/2ª opção nos cursos longos) e prova de 3h.",
      "Conversão automática para o perfil ALUNO após convocação e aprovação dos 3 documentos.",
    ],
    actions: [
      { label: "Inscrição e Prova On-line", href: "/painel/selecao" },
      { label: "Acompanhar Matrícula", href: "/painel/matricula" },
    ],
  },
};

export default function PortalShell() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [editions, setEditions] = useState<EditionPublic[]>([]);
  const [adminUsers, setAdminUsers] = useState<AdminUserItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);
  const [savingUserId, setSavingUserId] = useState<string | null>(null);

  const loadPortal = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const session = await getCurrentSession();
      setUser(session.user);

      const editionList = await listEditions();
      setEditions(editionList);

      if (session.user.role === "ADM") {
        const usersResp = await listAdminUsers();
        setAdminUsers(usersResp.items);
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
          : "Não foi possível carregar seu painel.",
      );
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    loadPortal();
  }, [loadPortal]);

  async function handleLogout() {
    await logoutSession().catch(() => undefined);
    router.push("/entrar");
    router.refresh();
  }

  async function handleRoleChange(targetUser: AdminUserItem, nextRole: UserRole) {
    if (nextRole === targetUser.role) return;
    setFeedbackMessage(null);
    setErrorMessage(null);
    setSavingUserId(targetUser.id);
    try {
      const updated = await updateAdminUser(targetUser.id, { role: nextRole });
      setAdminUsers((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
      setFeedbackMessage(
        `Perfil de ${updated.full_name} atualizado para ${updated.role}.`,
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível atualizar o perfil.",
      );
    } finally {
      setSavingUserId(null);
    }
  }

  async function handleToggleActive(targetUser: AdminUserItem) {
    setFeedbackMessage(null);
    setErrorMessage(null);
    setSavingUserId(targetUser.id);
    try {
      const updated = await updateAdminUser(targetUser.id, {
        is_active: !targetUser.is_active,
      });
      setAdminUsers((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
      setFeedbackMessage(
        `${updated.full_name} agora está ${
          updated.is_active ? "ativo(a)" : "desativado(a)"
        }.`,
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível alterar o status da conta.",
      );
    } finally {
      setSavingUserId(null);
    }
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <p className="text-sm text-secondary">
          Carregando painel autenticado...
        </p>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
        <div className="rounded-tr-[2rem] border border-dados/45 bg-dados/12 p-6 text-sm text-secondary">
          <p className="font-semibold">
            {errorMessage ?? "Sessão não encontrada."}
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={loadPortal}
              className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 font-display font-medium text-white hover:bg-text"
            >
              Tentar novamente
            </button>
            <Link
              href="/entrar"
              className="rounded-tr-[0.95rem] border border-secondary/25 bg-background px-4 py-2 font-semibold text-secondary"
            >
              Ir para login
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const roleMeta = ROLE_DESCRIPTION[user.role];
  const currentEdition = editions[0] ?? null;

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:py-16">
      <div className="border-b border-secondary/15 pb-8">
        <p className="text-sm font-medium text-secondary">
          Painel autenticado · {roleMeta.title}
        </p>
        <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-text sm:text-4xl">
          Olá, {user.full_name}
        </h1>
        <div className="mt-3 flex flex-wrap items-center gap-2.5 text-sm text-text">
          <span className="text-sm text-secondary/85">
            {user.email}
          </span>
          <span className="rounded-full border border-primary/35 bg-primary/15 px-3 py-0.5 text-sm font-semibold text-secondary">
            {user.role}
          </span>
          <span className="rounded-full border border-secondary/15 bg-background px-3 py-0.5 text-sm text-secondary">
            {user.auth_provider === "google" ? "Google OAuth" : "Conta local"}
          </span>
        </div>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="mt-6 rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      {feedbackMessage && (
        <div
          role="status"
          className="mt-6 rounded-tr-[1.25rem] border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedbackMessage}
        </div>
      )}

      <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 lg:col-span-7">
          <p className="text-sm font-medium text-secondary">
            Escopo do seu perfil
          </p>
          <h2 className="mt-2 font-display text-xl font-semibold text-text">
            {roleMeta.title}
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-text sm:text-base">
            {roleMeta.summary}
          </p>

          <ul className="mt-5 space-y-2.5 border-t border-secondary/10 pt-4">
            {roleMeta.nextModules.map((item) => (
              <li
                key={item}
                className="flex items-start gap-2.5 text-sm text-text"
              >
                <span
                  aria-hidden="true"
                  className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>

          <div className="mt-6 flex flex-wrap gap-3 border-t border-secondary/10 pt-4">
            {roleMeta.actions.map((action) => (
              <Link
                key={action.href}
                href={action.href}
                className="inline-flex items-center rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text"
              >
                {action.label}
              </Link>
            ))}
          </div>
        </section>

        <section className="flex flex-col justify-between rounded-tr-[2rem] bg-secondary p-6 text-white lg:col-span-5">
          <div>
            <p className="text-sm text-alternative">
              Base PostgreSQL conectada
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-white">
              {currentEdition ? currentEdition.title : "Ciclo 2027.1"}
            </h2>
            <p className="mt-2 text-sm text-white/85">
              Status atual:{" "}
              <span className="text-alternative">
                {currentEdition?.status ?? "planejada"}
              </span>
            </p>
          </div>

          <dl className="mt-6 grid grid-cols-2 gap-4 border-t border-white/15 pt-4">
            <div>
              <dt className="text-sm text-alternative/90">
                Minicursos
              </dt>
              <dd className="mt-1 font-display text-2xl font-semibold">
                {currentEdition?.minicursos_vacancies ?? 25} vagas
              </dd>
            </div>
            <div>
              <dt className="text-sm text-alternative/90">
                Cursos longos
              </dt>
              <dd className="mt-1 font-display text-2xl font-semibold">
                {currentEdition?.extensivo_vacancies_each ?? 10} / turma
              </dd>
            </div>
          </dl>
        </section>
      </div>

      {user.role === "ADM" && (
        <section
          aria-label="Gestão de Contas e Perfis"
          className="mt-10 rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-secondary">
                Administração · RBAC
              </p>
              <h2 className="mt-1 font-display text-2xl font-semibold text-text">
                Gestão de contas e perfis
              </h2>
            </div>
            <span className="text-sm text-secondary">
              {adminUsers.length} contas registradas
            </span>
          </div>

          <div className="mt-6 overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-secondary/15 text-sm text-secondary">
                  <th className="py-3 pr-4">Nome</th>
                  <th className="py-3 pr-4">E-mail</th>
                  <th className="py-3 pr-4">Perfil</th>
                  <th className="py-3 pr-4">Status</th>
                  <th className="py-3 text-right">Ação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-secondary/10">
                {adminUsers.map((account) => {
                  const isSelf = account.id === user.id;
                  const isProtectedOwner = account.is_protected_owner;
                  const isBusy = savingUserId === account.id;
                  return (
                    <tr key={account.id}>
                      <td className="py-3.5 pr-4 font-semibold text-secondary">
                        {account.full_name}
                        {isProtectedOwner && (
                          <span className="ml-2 rounded-full border border-dados/45 bg-dados/15 px-2 py-0.5 text-sm font-semibold text-secondary">
                            Proprietário
                          </span>
                        )}
                        {isSelf && (
                          <span className="ml-2 text-sm font-normal text-secondary">
                            (você)
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 pr-4 text-sm text-text">
                        {account.email}
                      </td>
                      <td className="py-3.5 pr-4">
                        <select
                          aria-label={`Perfil de ${account.full_name}`}
                          disabled={isSelf || isProtectedOwner || isBusy}
                          value={account.role}
                          onChange={(event) =>
                            handleRoleChange(
                              account,
                              event.target.value as UserRole,
                            )
                          }
                          className="rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-2.5 py-1.5 text-sm font-semibold text-secondary disabled:cursor-not-allowed disabled:opacity-60"
                        >
                          {ALL_ROLES.map((roleOption) => (
                            <option key={roleOption} value={roleOption}>
                              {roleOption}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="py-3.5 pr-4">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-sm font-semibold ${
                            account.is_active
                              ? "bg-computacao/15 text-secondary"
                              : "bg-fisica/12 text-fisica"
                          }`}
                        >
                          {account.is_active ? "Ativa" : "Desativada"}
                        </span>
                      </td>
                      <td className="py-3.5 text-right">
                        {isSelf ? (
                          <span className="text-sm text-secondary/60">
                            Conta atual
                          </span>
                        ) : isProtectedOwner ? (
                          <span className="text-sm text-secondary/60">
                            Conta protegida
                          </span>
                        ) : (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleToggleActive(account)}
                            className="rounded-tr-[0.95rem] border border-secondary/20 bg-surface px-3 py-1.5 text-sm font-semibold text-secondary transition-colors hover:border-secondary disabled:opacity-60"
                          >
                            {account.is_active ? "Desativar" : "Reativar"}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="mt-10 flex justify-end border-t border-secondary/10 pt-4">
        <button
          type="button"
          onClick={handleLogout}
          className="text-sm text-secondary underline decoration-secondary/25 underline-offset-4 transition-colors hover:text-fisica"
        >
          Encerrar sessão
        </button>
      </div>
    </div>
  );
}
