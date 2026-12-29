"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  createAdminUser,
  getCurrentSession,
  listAdminUsers,
  listEditions,
  listWaitingPasswordResets,
  logoutAllSessions,
  logoutSession,
  syncTeamProfileAccounts,
  updateAdminUser,
  type AdminUserItem,
  type AuthUser,
  type EditionPublic,
  type UserRole,
  type WaitingPasswordReset,
} from "@/lib/api";
import ClassNotices from "@/components/ClassNotices";
import Peca from "@/components/Peca";
import {
  CabecalhoPainel,
  PainelAvisoSessao,
  PainelCarregando,
  PainelPagina,
} from "@/components/painel/PainelUI";
import PasswordResetsPanel from "@/components/painel/PasswordResetsPanel";
import { EDITION_CONFIG } from "@/config/edition";
import { ROLE_LABELS } from "@/config/navigation";
import { listEditorPosts, type EditorPostItem } from "@/lib/blog";
import { buildRegistrationBadge } from "@/lib/edition-badge";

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
      "Blocos 2B e 2C ativos: seleção, matrículas, presença pelo celular, notas, Sheets e perfis da equipe.",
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
      { label: "Atividades Online", href: "/painel/atividades" },
      { label: "Dúvidas das Turmas", href: "/painel/duvidas" },
      { label: "Postulado, o Blog", href: "/painel/postulado" },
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
      { label: "Dúvidas das Turmas", href: "/painel/duvidas" },
    ],
  },
  MEMBRO: {
    title: "Equipe e Docentes do Axioma",
    summary:
      "Operação diária das turmas, chamada pelo celular e à mão, notas, tarefas, horas de extensão e chaves MCP.",
    nextModules: [
      "Fase 3 ativa: quadro de tarefas, registro de horas de extensão e emissão de chaves pessoais para o servidor axioma-mcp.",
      "Bloco 2C ativo: chamada pelo celular dos alunos e à mão na mesma lista, notas por questão, sync com Sheets e alerta de 2 faltas.",
      "Atividades online (opcional) com correção automática ligada à planilha de notas e fórum de dúvidas de cada turma.",
    ],
    actions: [
      { label: "Abrir Chamada", href: "/painel/chamada" },
      { label: "Lançar Notas & Sheets", href: "/painel/notas" },
      { label: "Atividades Online", href: "/painel/atividades" },
      { label: "Dúvidas das Turmas", href: "/painel/duvidas" },
      { label: "Tarefas e Horas", href: "/painel/tarefas" },
      { label: "Chaves de API / MCP", href: "/painel/chaves" },
      { label: "Gerir Turmas", href: "/painel/turmas" },
      { label: "Postulado, o Blog", href: "/painel/postulado" },
    ],
  },
  ALUNO: {
    title: "Área do Aluno",
    summary:
      "Acompanhamento individual de frequência, boletim detalhado e materiais da turma.",
    nextModules: [
      "Bloco 2C ativo: presença pelo celular aos sábados, notas detalhadas e materiais liberados.",
      "Atividades online, quando o professor usar, e fórum de dúvidas da turma.",
      "Escolha opcional para exibir ou omitir sua nota média no certificado de participação.",
    ],
    actions: [
      { label: "Presença e Frequência", href: "/painel/presenca" },
      { label: "Atividades Online", href: "/painel/atividades" },
      { label: "Boletim & Certificado", href: "/painel/notas" },
      { label: "Dúvidas da Turma", href: "/painel/duvidas" },
      { label: "Materiais da Turma", href: "/painel/materiais" },
      { label: "Ver minha Matrícula", href: "/painel/matricula" },
    ],
  },
  PUBLICO: {
    title: "Conta de Candidato / Visitante",
    summary:
      "Pronta para inscrição no processo seletivo 2027.1, prova online e envio de matrícula.",
    nextModules: [
      "Bloco 2B ativo: inscrição na Chamada 2027.1 (incluindo 1ª/2ª opção nos cursos longos) e prova de 3h.",
      "Conversão automática para o perfil ALUNO após convocação e aprovação dos 3 documentos.",
    ],
    actions: [
      { label: "Inscrição e Prova Online", href: "/painel/selecao" },
      { label: "Acompanhar Matrícula", href: "/painel/matricula" },
    ],
  },
};

export default function PortalShell() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [editions, setEditions] = useState<EditionPublic[]>([]);
  const [adminUsers, setAdminUsers] = useState<AdminUserItem[]>([]);
  const [passwordResets, setPasswordResets] = useState<
    WaitingPasswordReset[] | null
  >(null);
  const [blogPosts, setBlogPosts] = useState<EditorPostItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);
  const [savingUserId, setSavingUserId] = useState<string | null>(null);
  const [showCreateMember, setShowCreateMember] = useState(false);
  const [newMemberEmail, setNewMemberEmail] = useState("");
  const [newMemberName, setNewMemberName] = useState("");
  const [newMemberRole, setNewMemberRole] = useState<
    "ADM" | "SUPERVISOR" | "MEMBRO"
  >("MEMBRO");
  const [newMemberActive, setNewMemberActive] = useState(true);
  const [creatingMember, setCreatingMember] = useState(false);
  const [syncingProfiles, setSyncingProfiles] = useState(false);

  const loadPortal = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      // As edições não dependem do perfil e saem junto com a sessão. A lista de
      // contas é rota de administração: só é pedida depois de a sessão dizer
      // que é ADM, e já em paralelo com as edições que ainda estiverem a
      // caminho. Os `.catch` vazios só evitam "unhandled rejection" se outra
      // chamada falhar antes; cada erro continua sendo tratado no seu `await`,
      // na mesma ordem de antes (sessão, edições, contas).
      const editionsRequest = listEditions();
      editionsRequest.catch(() => undefined);

      const session = await getCurrentSession();
      setUser(session.user);

      const usersRequest =
        session.user.role === "ADM" ? listAdminUsers() : null;
      usersRequest?.catch(() => undefined);
      // Se só esta consulta falhar, o quadro das senhas avisa e o resto abre.
      const resetsRequest =
        session.user.role === "ADM"
          ? listWaitingPasswordResets().catch(() => null)
          : null;
      const postsRequest = ["ADM", "MEMBRO"].includes(session.user.role)
        ? listEditorPosts().catch(() => [])
        : [];

      const editionList = await editionsRequest;
      setEditions(editionList);

      if (usersRequest) {
        const usersResp = await usersRequest;
        setAdminUsers(usersResp.items);
      }
      setPasswordResets(await resetsRequest);
      setBlogPosts(await postsRequest);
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

  async function handleLogoutAll() {
    await logoutAllSessions().catch(() => undefined);
    router.push("/entrar");
    router.refresh();
  }

  async function handleCreateMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFeedbackMessage(null);
    setErrorMessage(null);
    setCreatingMember(true);
    try {
      const created = await createAdminUser({
        email: newMemberEmail.trim(),
        full_name: newMemberName.trim() || null,
        role: newMemberRole,
        is_active: newMemberActive,
      });
      setAdminUsers((prev) => [created, ...prev]);
      setNewMemberEmail("");
      setNewMemberName("");
      setNewMemberRole("MEMBRO");
      setNewMemberActive(true);
      setShowCreateMember(false);
      setFeedbackMessage(
        `Integrante ${created.email} pré-cadastrado(a) como ${ROLE_LABELS[created.role]} (${created.is_active ? "ativa" : "desativada"}).`,
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível pré-cadastrar o integrante.",
      );
    } finally {
      setCreatingMember(false);
    }
  }

  async function handleSyncFromProfiles() {
    setFeedbackMessage(null);
    setErrorMessage(null);
    setSyncingProfiles(true);
    try {
      const res = await syncTeamProfileAccounts();
      const usersResp = await listAdminUsers();
      setAdminUsers(usersResp.items);
      setFeedbackMessage(
        `Contas sincronizadas dos perfis publicados: ${res.created_active} ativa(s), ${res.created_inactive} inativa(s), ${res.already_exists} já existia(m)` +
          (res.skipped > 0 ? `, ${res.skipped} ignorada(s).` : "."),
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível sincronizar as contas a partir dos perfis.",
      );
    } finally {
      setSyncingProfiles(false);
    }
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
    return <PainelCarregando texto="Carregando o seu painel..." />;
  }

  if (!user) {
    return (
      <PainelAvisoSessao
        mensagem={errorMessage ?? "Sessão não encontrada."}
        aoTentar={loadPortal}
      />
    );
  }

  const roleMeta = ROLE_DESCRIPTION[user.role];
  const postsToReview =
    user.role === "ADM"
      ? blogPosts.filter(({ status }) => status === "em_revisao").length
      : 0;
  const returnedPosts = blogPosts.filter(
    ({ review_note, created_by_id }) =>
      review_note && created_by_id === user.id,
  );
  const currentEdition = editions[0] ?? null;

  return (
    <PainelPagina>
      <CabecalhoPainel
        titulo={`Olá, ${user.full_name}`}
        descricao={roleMeta.title}
        friso={0}
        direita={
          <div className="flex flex-wrap items-center gap-2.5 text-base">
            <span className="text-secondary">{user.email}</span>
            <span className="etiqueta border-primary/40 bg-primary/15 text-secondary">
              {ROLE_LABELS[user.role]}
            </span>
            <span className="etiqueta border-secondary/25 bg-surface text-secondary">
              {user.auth_provider === "google" ? "Google institucional" : "Conta local"}
            </span>
          </div>
        }
      />

      {errorMessage && (
        <div role="alert" className="aviso aviso-erro mb-6">
          {errorMessage}
        </div>
      )}

      {feedbackMessage && (
        <div role="status" className="aviso aviso-ok mb-6">
          {feedbackMessage}
        </div>
      )}

      {user.role !== "PUBLICO" && <ClassNotices />}

      {passwordResets !== null && passwordResets.length > 0 && (
        <p className="aviso aviso-atencao mb-6">
          {passwordResets.length === 1
            ? "Uma pessoa esqueceu a senha e espera um link."
            : `${passwordResets.length} pessoas esqueceram a senha e esperam um link.`}{" "}
          <a href="#senhas-esquecidas" className="link-texto">
            Ver pedidos
          </a>
        </p>
      )}

      {postsToReview > 0 && (
        <p className="aviso aviso-atencao mb-6">
          {postsToReview === 1
            ? "Um texto do blog espera revisão."
            : `${postsToReview} textos do blog esperam revisão.`}{" "}
          <Link href="/painel/postulado" className="link-texto">
            Ver no Postulado
          </Link>
        </p>
      )}

      {returnedPosts.map(({ id, title }) => (
        <p key={id} className="aviso aviso-atencao mb-6">
          O seu texto do blog voltou da revisão com um recado:{" "}
          <Link href={`/painel/postulado/${id}`} className="link-texto">
            {title}
          </Link>
        </p>
      ))}

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
        <section className="cartao p-6 sm:p-8 lg:col-span-7">
          <h2 className="font-display text-2xl font-semibold text-text">
            O que o seu perfil faz aqui
          </h2>
          <p className="mt-3 text-base leading-relaxed text-text">
            {roleMeta.summary}
          </p>

          <ul className="mt-6 space-y-3">
            {roleMeta.nextModules.map((item) => (
              <li
                key={item}
                className="flex items-start gap-3 text-base leading-relaxed text-text"
              >
                <Peca
                  forma="quarto"
                  className="mt-1.5 h-3.5 w-3.5 shrink-0 text-primary"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>

          <h3 className="mt-8 border-t-2 border-secondary pt-6 font-display text-lg font-semibold text-text">
            Atalhos
          </h3>
          <ul className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {roleMeta.actions.map((action) => (
              <li key={action.href}>
                <Link
                  href={action.href}
                  className="group flex min-h-14 items-center justify-between gap-3 rounded-tr-[1.25rem] border border-secondary/15 bg-surface px-4 py-3 font-display text-[1.0625rem] font-medium text-text transition-colors hover:border-secondary hover:bg-alternative/40"
                >
                  <span>{action.label}</span>
                  <Peca
                    forma="quarto"
                    className="peca-gira h-4 w-4 shrink-0 text-secondary"
                  />
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section className="painel-escuro flex flex-col justify-between p-6 sm:p-8 lg:col-span-5">
          <div>
            <h2 className="font-display text-3xl font-semibold leading-tight text-white">
              {currentEdition ? currentEdition.title : "Ciclo 2027.1"}
            </h2>
            {currentEdition && (
              <p className="mt-3 text-base text-alternative">
                {buildRegistrationBadge(currentEdition, EDITION_CONFIG)}
              </p>
            )}
          </div>

          <dl className="mt-8 grid grid-cols-2 gap-4 border-t border-white/20 pt-5">
            <div>
              <dt className="text-base text-alternative">Minicursos</dt>
              <dd className="mt-1 font-display text-3xl font-semibold">
                {currentEdition?.minicursos_vacancies ?? 25} vagas
              </dd>
            </div>
            <div>
              <dt className="text-base text-alternative">Cursos longos</dt>
              <dd className="mt-1 font-display text-3xl font-semibold">
                {currentEdition?.extensivo_vacancies_each ?? 10} por turma
              </dd>
            </div>
          </dl>
        </section>
      </div>

      {user.role === "ADM" && (
        <PasswordResetsPanel
          requests={passwordResets}
          onIssued={(email) =>
            setPasswordResets(
              (prev) => prev && prev.filter((item) => item.email !== email),
            )
          }
        />
      )}

      {user.role === "ADM" && (
        <section
          aria-labelledby="titulo-contas"
          className="cartao mt-10 p-6 sm:p-8"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2
                id="titulo-contas"
                className="font-display text-2xl font-semibold text-text"
              >
                Contas e perfis de acesso
              </h2>
              <span className="text-base text-secondary">
                {adminUsers.length} contas registradas
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={syncingProfiles}
                onClick={handleSyncFromProfiles}
                className="botao-mini botao-contorno"
              >
                {syncingProfiles ? "Sincronizando..." : "Sincronizar dos perfis"}
              </button>
              <button
                type="button"
                onClick={() => setShowCreateMember((prev) => !prev)}
                className="botao-mini botao-principal"
              >
                {showCreateMember ? "Cancelar" : "+ Adicionar integrante"}
              </button>
            </div>
          </div>

          {showCreateMember && (
            <form
              onSubmit={handleCreateMember}
              className="mt-5 grid gap-3 rounded-tr-[1.5rem] border border-secondary/20 bg-surface p-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1.2fr)_auto_auto_auto] lg:items-end"
            >
              <label className="space-y-1">
                <span className="block text-sm font-medium text-secondary">
                  E-mail institucional *
                </span>
                <input
                  type="email"
                  required
                  value={newMemberEmail}
                  onChange={(event) => setNewMemberEmail(event.target.value)}
                  placeholder="nome@impatech.edu.br"
                  className="campo-compacto w-full"
                />
              </label>

              <label className="space-y-1">
                <span className="block text-sm font-medium text-secondary">
                  Nome completo (opcional)
                </span>
                <input
                  type="text"
                  maxLength={120}
                  value={newMemberName}
                  onChange={(event) => setNewMemberName(event.target.value)}
                  placeholder="Nome para exibição"
                  className="campo-compacto w-full"
                />
              </label>

              <label className="space-y-1">
                <span className="block text-sm font-medium text-secondary">
                  Perfil
                </span>
                <select
                  value={newMemberRole}
                  onChange={(event) =>
                    setNewMemberRole(
                      event.target.value as "ADM" | "SUPERVISOR" | "MEMBRO",
                    )
                  }
                  className="campo-compacto w-full min-w-32"
                >
                  <option value="MEMBRO">{ROLE_LABELS.MEMBRO}</option>
                  <option value="SUPERVISOR">{ROLE_LABELS.SUPERVISOR}</option>
                  <option value="ADM">{ROLE_LABELS.ADM}</option>
                </select>
              </label>

              <label className="space-y-1">
                <span className="block text-sm font-medium text-secondary">
                  Situação
                </span>
                <select
                  value={newMemberActive ? "ativa" : "inativa"}
                  onChange={(event) =>
                    setNewMemberActive(event.target.value === "ativa")
                  }
                  className="campo-compacto w-full min-w-36"
                >
                  <option value="ativa">Ativa</option>
                  <option value="inativa">Desativada (ex-membro)</option>
                </select>
              </label>

              <button
                type="submit"
                disabled={creatingMember}
                className="botao-mini botao-principal"
              >
                {creatingMember ? "Salvando..." : "Salvar"}
              </button>
            </form>
          )}

          <div
            className="mt-6 overflow-x-auto"
            tabIndex={0}
            role="region"
            aria-label="Tabela de contas da plataforma"
          >
            <table className="tabela-painel tabela-cartoes sm:min-w-[640px]">
              <thead>
                <tr>
                  <th>Nome</th>
                  <th>E-mail</th>
                  <th>Perfil</th>
                  <th>Situação</th>
                  <th className="text-right">Ação</th>
                </tr>
              </thead>
              <tbody>
                {adminUsers.map((account) => {
                  const isSelf = account.id === user.id;
                  const isProtectedOwner = account.is_protected_owner;
                  const isBusy = savingUserId === account.id;
                  return (
                    <tr key={account.id}>
                      <td data-rotulo="Nome" className="py-3.5 pr-4 font-medium text-text">
                        {account.full_name}
                        {isProtectedOwner && (
                          <span className="etiqueta ml-2 border-dados/50 bg-dados/15 text-secondary">
                            Proprietário
                          </span>
                        )}
                        {isSelf && (
                          <span className="ml-2 font-normal text-secondary">
                            (você)
                          </span>
                        )}
                      </td>
                      <td data-rotulo="E-mail" className="py-3.5 pr-4 text-text">{account.email}</td>
                      <td data-rotulo="Perfil" className="py-3.5 pr-4">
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
                          className="campo-compacto w-auto min-w-36 font-medium text-secondary"
                        >
                          {ALL_ROLES.map((roleOption) => (
                            <option key={roleOption} value={roleOption}>
                              {ROLE_LABELS[roleOption]}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td data-rotulo="Situação" className="py-3.5 pr-4">
                        <span
                          className={`etiqueta ${
                            account.is_active
                              ? "border-computacao/40 bg-computacao/15 text-secondary"
                              : "border-fisica/35 bg-fisica/10 text-fisica"
                          }`}
                        >
                          {account.is_active ? "Ativa" : "Desativada"}
                        </span>
                      </td>
                      <td
                        data-rotulo="Ação"
                        className="tabela-cartoes-acoes py-3.5 text-right"
                      >
                        {isSelf ? (
                          <span className="text-secondary/80">Conta atual</span>
                        ) : isProtectedOwner ? (
                          <span className="text-secondary/80">
                            Conta protegida
                          </span>
                        ) : (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleToggleActive(account)}
                            className="botao-mini botao-contorno"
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

      <div className="mt-12 flex flex-wrap justify-end gap-6">
        <button
          type="button"
          onClick={handleLogoutAll}
          className="link-texto text-base text-secondary hover:text-fisica"
        >
          Sair de todos os aparelhos
        </button>
        <button
          type="button"
          onClick={handleLogout}
          className="link-texto text-base hover:text-fisica"
        >
          Encerrar sessão
        </button>
      </div>
    </PainelPagina>
  );
}
