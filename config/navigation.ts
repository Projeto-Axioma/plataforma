import type { UserRole } from "@/lib/api";

export interface NavItem {
  label: string;
  href: string;
}

export interface PortalModuleSpec {
  slug: string;
  title: string;
  phaseLabel: string;
  allowedRoles: UserRole[];
  summary: string;
  plannedFeatures: string[];
}

const PUBLIC_NAV_LINKS: NavItem[] = [
  { label: "Sobre", href: "/sobre" },
  { label: "Cursos", href: "/catalogo" },
  { label: "Equipe", href: "/equipe" },
  { label: "Seleção", href: "/selecao" },
  { label: "Contato", href: "/contato" },
];

export const BLOG_NAV_LINK: NavItem = {
  label: "Postulado, o blog",
  href: "/postulado",
};

/** O blog só entra quando há texto publicado (`hasPublishedPosts`, em lib/blog-public.ts). */
export function publicNavLinks(showBlog: boolean): NavItem[] {
  return showBlog ? [...PUBLIC_NAV_LINKS, BLOG_NAV_LINK] : PUBLIC_NAV_LINKS;
}

export const ROLE_LABELS: Record<UserRole, string> = {
  ADM: "ADM",
  SUPERVISOR: "Supervisor",
  MEMBRO: "Membro",
  ALUNO: "Aluno",
  PUBLICO: "Público",
};

export const ROLE_NAV_LINKS: Record<UserRole, NavItem[]> = {
  PUBLICO: [
    { label: "Seleção", href: "/painel/selecao" },
    { label: "Matrícula", href: "/painel/matricula" },
    { label: "Documentos", href: "/painel/documentos" },
  ],
  ALUNO: [
    { label: "Início", href: "/painel" },
    { label: "Presença", href: "/painel/presenca" },
    { label: "Atividades", href: "/painel/atividades" },
    { label: "Notas", href: "/painel/notas" },
    { label: "Dúvidas", href: "/painel/duvidas" },
    { label: "Materiais", href: "/painel/materiais" },
  ],
  MEMBRO: [
    { label: "Turmas", href: "/painel/turmas" },
    { label: "Chamada", href: "/painel/chamada" },
    { label: "Atividades", href: "/painel/atividades" },
    { label: "Notas", href: "/painel/notas" },
    { label: "Dúvidas", href: "/painel/duvidas" },
    { label: "Tarefas", href: "/painel/tarefas" },
  ],
  SUPERVISOR: [
    { label: "Dashboard", href: "/painel/dashboard" },
    { label: "Seleção", href: "/painel/selecao" },
    { label: "Turmas", href: "/painel/turmas" },
    { label: "Dúvidas", href: "/painel/duvidas" },
    { label: "Tarefas", href: "/painel/tarefas" },
    { label: "Chaves MCP", href: "/painel/chaves" },
  ],
  ADM: [
    { label: "Seleção", href: "/painel/selecao" },
    { label: "Matrículas", href: "/painel/matricula" },
    { label: "Turmas", href: "/painel/turmas" },
    { label: "Equipe", href: "/painel/equipe" },
    { label: "Dashboard", href: "/painel/dashboard" },
    { label: "Auditoria", href: "/painel/auditoria" },
  ],
};

export const PORTAL_MODULES: Record<string, PortalModuleSpec> = {
  selecao: {
    slug: "selecao",
    title: "Processo Seletivo e Provas",
    phaseLabel: "Bloco 2B · Ativo",
    allowedRoles: ["PUBLICO", "ALUNO", "ADM", "SUPERVISOR"],
    summary:
      "Inscrição no Ciclo 2027.1 (incluindo 1ª e 2ª opção nos cursos longos), solicitação de reingresso por egressos e realização da prova objetiva online de 3 horas.",
    plannedFeatures: [
      "Formulário de inscrição na Chamada 2027.1 (25 vagas em minicursos e 10 por curso longo).",
      "Banco de questões objetivas e ambiente cronometrado com salvamento contínuo.",
      "Correção automática, alocação equilibrada e convocação pelo ADM.",
    ],
  },
  matricula: {
    slug: "matricula",
    title: "Convocação e Matrícula",
    phaseLabel: "Bloco 2B · Ativo",
    allowedRoles: ["PUBLICO", "ALUNO", "ADM"],
    summary:
      "Confirmação de vaga após aprovação, envio dos documentos exigidos e validação dos termos de autorização para ativação da conta de aluno.",
    plannedFeatures: [
      "Envio seguro de identidade, comprovante de escolaridade e termo assinado à mão.",
      "Sinalização de pendências e prazo para reenvio ou correção de documentos.",
      "Ativação automática do vínculo na turma e conversão da conta para ALUNO.",
    ],
  },
  documentos: {
    slug: "documentos",
    title: "Documentos e Certificados",
    phaseLabel: "Fase 3 · Planejado",
    allowedRoles: ["PUBLICO", "ALUNO", "ADM"],
    summary:
      "Consulta e recuperação segura de certificados de participação já emitidos pelo IMPA Tech.",
    plannedFeatures: [
      "Fluxo dedicado de verificação de identidade para ex-alunos do projeto.",
      "Disponibilização dos documentos oficiais emitidos pela CIE (IMPA Tech).",
    ],
  },
  presenca: {
    slug: "presenca",
    title: "Presença",
    phaseLabel: "Bloco 2C · Ativo",
    allowedRoles: ["ALUNO", "ADM"],
    summary:
      "Presença aos sábados pelo celular cadastrado do aluno, com o QR Code da sala, e acompanhamento da frequência.",
    plannedFeatures: [
      "Cadastro do celular uma vez, confirmado pela equipe na primeira aula.",
      "Histórico individual de encontros presentes, faltas e justificativas.",
    ],
  },
  notas: {
    slug: "notas",
    title: "Notas, Testes e Desempenho",
    phaseLabel: "Bloco 2C · Ativo",
    allowedRoles: ["ALUNO", "MEMBRO", "ADM"],
    summary:
      "Consulta individual detalhada para alunos e lançamento completo de avaliações para docentes, com sincronização opcional com Google Sheets.",
    plannedFeatures: [
      "Minicursos (testes por questão + apresentações) e cursos longos (listas + provas).",
      "Pré-visualização de diff ao importar/sincronizar com planilhas-espelho no Drive.",
      "Opção do aluno para incluir ou omitir a nota média no certificado de participação.",
    ],
  },
  materiais: {
    slug: "materiais",
    title: "Materiais das Turmas",
    phaseLabel: "Bloco 2C · Ativo",
    allowedRoles: ["ALUNO", "MEMBRO", "ADM"],
    summary:
      "Acesso organizado às notas de aula, listas de exercícios e gabaritos liberados pelo docente a partir do repositório Projeto-Axioma/aulas.",
    plannedFeatures: [
      "Sincronização automática de Notas de Aulas/ e Exercicios/ por turma ativa.",
      "Liberação controlada de provas e gabaritos comentados por data ou professor.",
    ],
  },
  turmas: {
    slug: "turmas",
    title: "Gestão de Turmas e Termos",
    phaseLabel: "Bloco 2C · Ativo",
    allowedRoles: ["MEMBRO", "ADM", "SUPERVISOR"],
    summary:
      "Visualização das turmas do semestre, lista de alunos matriculados, frequência, alertas de evasão e vínculo com Google Sheets.",
    plannedFeatures: [
      "Lista de alunos matriculados e acompanhamento da frequência.",
      "Vínculo com planilha-espelho no Drive e conteúdo pedagógico no GitHub.",
    ],
  },
  chamada: {
    slug: "chamada",
    title: "Chamada",
    phaseLabel: "Bloco 2C · Ativo",
    allowedRoles: ["MEMBRO", "ADM"],
    summary:
      "Chamada de sábado em uma lista só: os alunos marcam pelo celular, com o QR Code da sala, e a equipe lança à mão quem precisar.",
    plannedFeatures: [
      "Lançamento à mão (Presente, Justificada ou Falta) para quem está sem celular ou sem internet.",
      "Celulares dos alunos confirmados pela equipe e contagem da sala ao encerrar.",
      "Alerta automático de evasão ao detectar 2 sábados seguidos de ausência.",
    ],
  },
  tarefas: {
    slug: "tarefas",
    title: "Tarefas da Equipe e Horas de Extensão",
    phaseLabel: "Bloco 3A · Ativo",
    allowedRoles: ["MEMBRO", "ADM", "SUPERVISOR"],
    summary:
      "Quadro operacional de prazos da equipe integrado ao registro automático de horas dedicadas para envio à secretaria do IMPA Tech.",
    plannedFeatures: [
      "Lista e Kanban com responsáveis, prazos, categorias e links para Drive ou GitHub.",
      "Registro único de horas de extensão vinculado às atividades concluídas.",
      "Exportação padronizada por integrante, categoria e período letivo.",
    ],
  },
  dashboard: {
    slug: "dashboard",
    title: "Dashboard",
    phaseLabel: "Bloco 3B · Ativo",
    allowedRoles: ["SUPERVISOR", "ADM"],
    summary:
      "Visão consolidada (somente leitura para supervisão) com indicadores de frequência, notas finais, evasão, horas de extensão e comparação entre edições.",
    plannedFeatures: [
      "Indicadores da edição atual em comparação com o histórico das turmas anteriores.",
      "Resumo de elegibilidade para certificação, histograma de notas e alertas de retenção.",
      "Exportação institucional em CSV sem dados pessoais de alunos.",
    ],
  },
  edicoes: {
    slug: "edicoes",
    title: "Histórico de Edições",
    phaseLabel: "Bloco 2B / Fase 3 · Em evolução",
    allowedRoles: ["SUPERVISOR", "ADM"],
    summary:
      "Consulta comparativa entre ciclos semestrais do Projeto Axioma (vagas ofertadas, concluintes e modalidades).",
    plannedFeatures: [
      "Linha do tempo de edições (2025.2 Piloto, 2026.1, 2026.2 e 2027.1+).",
      "Filtros por curso longo, minicurso e período letivo.",
    ],
  },
  relatorios: {
    slug: "relatorios",
    title: "Insumos para Relatório Institucional",
    phaseLabel: "Fase 3 / Fase 4 · Planejado",
    allowedRoles: ["SUPERVISOR", "ADM"],
    summary:
      "Consolidação e exportação de totais agregados para apoiar a redação e revisão do relatório institucional anual.",
    plannedFeatures: [
      "Exportação estruturada de totais sem expor dados sensíveis em massa.",
      "Separação por cursos longos, minicursos, frequência média e concluintes.",
    ],
  },
  auditoria: {
    slug: "auditoria",
    title: "Auditoria e Chaves MCP",
    phaseLabel: "Bloco 3C · Ativo",
    allowedRoles: ["ADM"],
    summary:
      "Trilha de auditoria das operações administrativas e gestão completa das chaves pessoais revogáveis para agentes de IA (axioma-mcp).",
    plannedFeatures: [
      "Histórico de eventos registrados em audit_logs (web, MCP e sync com Drive).",
      "Emissão, revisão de escopo e revogação imediata de chaves da equipe.",
    ],
  },
  chaves: {
    slug: "chaves",
    title: "Chaves de API e MCP",
    phaseLabel: "Bloco 3C · Ativo",
    allowedRoles: ["ADM", "SUPERVISOR", "MEMBRO"],
    summary:
      "Geração e revogação de chaves pessoais (axm_...) para conectar agentes de IA ao servidor axioma-mcp com escopo compatível ao seu perfil.",
    plannedFeatures: [
      "Emissão em escopo somente leitura ou leitura e escrita (conforme perfil).",
      "Snippet JSON pronto para Claude Desktop, Claude Code, Antigravity e Codex.",
    ],
  },
};
