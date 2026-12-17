import type { TeamGroupMeta, TeamMember } from "@/types";

export const TEAM_GROUPS: TeamGroupMeta[] = [
  {
    id: "coordenacao",
    number: "01",
    label: "Coordenação",
    description:
      "Orientação institucional e consultoria científica junto ao IMPA e ao IMPA Tech.",
  },
  {
    id: "professores",
    number: "02",
    label: "Professores",
    description:
      "Graduandos responsáveis pela preparação e condução das aulas presenciais aos sábados.",
  },
  {
    id: "organizacao",
    number: "03",
    label: "Organização",
    description:
      "Frente estudantil que coordena calendário, comunicação, registros e operação do projeto.",
  },
];

export const TEAM_MEMBERS: TeamMember[] = [
  // Coordenação
  {
    id: "coord-cilene-rodrigues",
    name: "Profª Cilene Rodrigues",
    role: "Orientação acadêmica · IMPA Tech",
    group: "coordenacao",
    bio: "Orienta o desenvolvimento pedagógico e a integração institucional do Projeto Axioma junto ao bacharelado.",
    photoSrc: null,
    photoAlt: "Retrato de Profª Cilene Rodrigues, orientação acadêmica do Projeto Axioma.",
    initials: "CR",
    accent: "primary",
  },
  {
    id: "coord-vinicius-ramos",
    name: "Prof. Vinicius Ramos",
    role: "Consultoria científica e pedagógica · IMPA",
    group: "coordenacao",
    bio: "Pesquisador do IMPA que acompanha a estrutura matemática das trilhas e a formação docente dos graduandos.",
    photoSrc: null,
    photoAlt: "Retrato de Prof. Vinicius Ramos, consultor científico do Projeto Axioma.",
    initials: "VR",
    accent: "secondary",
  },

  // Professores (espaços preparados para preenchimento posterior)
  {
    id: "prof-algebra",
    name: "Docente — Álgebra",
    role: "Curso Extensivo · A definir",
    group: "professores",
    bio: "Espaço reservado para foto e apresentação do professor ou professora responsável pela frente de Álgebra.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato docente de Álgebra.",
    initials: "AL",
    accent: "primary",
  },
  {
    id: "prof-analise",
    name: "Docente — Análise",
    role: "Curso Extensivo · A definir",
    group: "professores",
    bio: "Espaço reservado para foto e apresentação do professor ou professora responsável pela frente de Análise.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato docente de Análise.",
    initials: "AN",
    accent: "secondary",
  },
  {
    id: "prof-calculo-probabilidade",
    name: "Docente — Cálculo com Probabilidade",
    role: "Curso Extensivo · A definir",
    group: "professores",
    bio: "Espaço reservado para foto e apresentação do professor ou professora responsável pela frente de Cálculo com Probabilidade.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato docente de Cálculo com Probabilidade.",
    initials: "CP",
    accent: "computacao",
  },
  {
    id: "prof-minicursos",
    name: "Docentes — Minicursos",
    role: "Módulos temáticos · A definir",
    group: "professores",
    bio: "Espaço reservado para apresentação da equipe docente que conduz os minicursos temáticos ao longo do ciclo.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato da equipe de minicursos.",
    initials: "MC",
    accent: "dados",
  },

  // Organização (espaços preparados para preenchimento posterior)
  {
    id: "org-coordenacao-discente",
    name: "Coordenação discente",
    role: "Organização geral · A definir",
    group: "organizacao",
    bio: "Espaço reservado para apresentação dos estudantes responsáveis pela articulação geral do projeto no semestre.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato da coordenação discente.",
    initials: "CD",
    accent: "primary",
  },
  {
    id: "org-gestao-secretaria",
    name: "Gestão e secretaria",
    role: "Operação e turmas · A definir",
    group: "organizacao",
    bio: "Espaço reservado para apresentação da frente que acompanha presença, termos, certificados e rotina dos sábados.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato da equipe de gestão e secretaria.",
    initials: "GS",
    accent: "computacao",
  },
  {
    id: "org-comunicacao-plataforma",
    name: "Comunicação e plataforma",
    role: "Divulgação e tecnologia · A definir",
    group: "organizacao",
    bio: "Espaço reservado para apresentação de quem cuida da identidade visual, canais públicos e plataforma digital.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato da equipe de comunicação e plataforma.",
    initials: "PL",
    accent: "fisica",
  },
];
