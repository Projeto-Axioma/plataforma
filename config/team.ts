import { COURSES_CATALOG } from "@/data/courses";
import type { MediaAccent, TeamGroupMeta, TeamMember } from "@/types";

const CORES: MediaAccent[] = ["primary", "secondary", "computacao", "dados", "fisica"];
const MINUSCULAS = new Set(["a", "à", "às", "as", "com", "da", "das", "de", "do", "dos", "e", "o", "os"]);

function iniciais(titulo: string): string {
  const palavras = titulo.split(/\s+/).filter((p) => !MINUSCULAS.has(p.toLowerCase()));
  return palavras
    .slice(0, 2)
    .map((p) => p[0])
    .join("")
    .toUpperCase();
}

/**
 * Espaços reservados até a equipe preencher.
 * Cursos longos: dois docentes e até dois monitores por curso.
 * Minicursos: um docente por minicurso e alguns monitores, sem curso fixo.
 */
const LONGOS = COURSES_CATALOG.filter((c) => c.modality === "extensivo");
const MINIS = COURSES_CATALOG.filter((c) => c.modality === "minicurso");

const EQUIPE_DOS_LONGOS: TeamMember[] = LONGOS.flatMap((curso, i) =>
  (["docente", "monitor"] as const).flatMap((duty) =>
    [1, 2].map((k): TeamMember => ({
      id: `${duty}-${curso.slug}-${k}`,
      name: `${duty === "docente" ? "Docente" : "Monitor"} ${k}, a definir`,
      role: `${duty === "docente" ? "Docente" : "Monitoria"} · ${curso.title}`,
      course: curso.slug,
      duty,
      group: "cursos-longos",
      bio: `Espaço reservado para foto e apresentação de quem ${
        duty === "docente" ? "dá" : "é monitor de"
      } ${curso.title}.`,
      photoSrc: null,
      photoAlt: `Espaço reservado para retrato de ${duty} de ${curso.title}.`,
      initials: iniciais(curso.title),
      accent: CORES[(i * 2 + k) % CORES.length],
      isPlaceholder: true,
    })),
  ),
);

const EQUIPE_DOS_MINICURSOS: TeamMember[] = [
  ...MINIS.map((curso, i): TeamMember => ({
    id: `docente-${curso.slug}`,
    name: "Docente a definir",
    role: `Docente · ${curso.title}`,
    course: curso.slug,
    duty: "docente",
    group: "minicursos",
    bio: `Espaço reservado para foto e apresentação de quem dá ${curso.title}.`,
    photoSrc: null,
    photoAlt: `Espaço reservado para retrato docente de ${curso.title}.`,
    initials: iniciais(curso.title),
    accent: CORES[i % CORES.length],
    isPlaceholder: true,
  })),
  ...[1, 2, 3].map((k): TeamMember => ({
    id: `monitor-minicursos-${k}`,
    name: `Monitor ${k}, a definir`,
    role: "Monitoria · Minicursos",
    duty: "monitor",
    group: "minicursos",
    bio: "Espaço reservado para foto e apresentação de quem é monitor dos minicursos.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato de monitor dos minicursos.",
    initials: "MO",
    accent: CORES[(k + 1) % CORES.length],
    isPlaceholder: true,
  })),
];

/**
 * Seções que a API de perfis aceita (`TeamSection`). O painel do ADM usa esta
 * lista para escolher a seção de um perfil: não ponha aqui frentes que a API
 * não conhece.
 */
export const TEAM_GROUPS: TeamGroupMeta[] = [
  {
    id: "coordenacao",
    number: "01",
    label: "Coordenação",
    description: "",
  },
  {
    id: "professores",
    number: "05",
    label: "Professores",
    description:
      "Graduandos do IMPA Tech que ministram aulas e acompanham as turmas do Projeto Axioma.",
  },
  {
    id: "organizacao",
    number: "06",
    label: "Organização",
    description:
      "Estudantes que coordenam o calendário, a comunicação, os registros e a operação do projeto.",
  },
  {
    id: "fundadores",
    number: "02",
    label: "Equipe fundadora",
    description:
      "Estudantes que criaram o Projeto Axioma e estruturaram as primeiras turmas no IMPA Tech.",
  },
  {
    id: "ex_membros",
    number: "07",
    label: "Ex-membros",
    description:
      "Quem já passou pelo Axioma e ajudou a construir o projeto.",
  },
];

/**
 * Frentes da página Equipe, na ordem do carrossel. "cursos-longos" e
 * "minicursos" são só de exibição (ver lib/team.ts).
 */
export const TEAM_PAGE_GROUPS: TeamGroupMeta[] = [
  {
    id: "coordenacao",
    number: "01",
    label: "Coordenação",
    description: "",
  },
  {
    id: "fundadores",
    number: "02",
    label: "Equipe fundadora",
    description:
      "Estudantes que criaram o Projeto Axioma e estruturaram as primeiras turmas no IMPA Tech.",
  },
  {
    id: "cursos-longos",
    number: "03",
    label: "Cursos longos",
    description:
      "Graduandos que preparam e dão as aulas dos cursos longos, com os monitores de cada curso.",
  },
  {
    id: "minicursos",
    number: "04",
    label: "Minicursos",
    description:
      "Graduandos que dão os minicursos de cada ciclo e os monitores que acompanham as turmas.",
  },
  {
    id: "professores",
    number: "05",
    label: "Professores",
    description:
      "Graduandos do IMPA Tech que ministram aulas e acompanham as turmas do Projeto Axioma.",
  },
  {
    id: "organizacao",
    number: "06",
    label: "Organização",
    description:
      "Estudantes que coordenam o calendário, a comunicação, os registros e a operação do projeto.",
  },
  {
    id: "ex_membros",
    number: "07",
    label: "Ex-membros",
    description:
      "Quem já passou pelo Axioma e ajudou a construir o projeto.",
  },
];

export const TEAM_MEMBERS: TeamMember[] = [
  // Coordenação
  {
    id: "coord-cilene-rodrigues",
    name: "Profª Cilene Rodrigues",
    role: "Orientação acadêmica · IMPA Tech e PUC-Rio",
    group: "coordenacao",
    bio: "Linguista, professora do IMPA Tech e da PUC-Rio. Fez doutorado na Universidade de Maryland, nos Estados Unidos, e pesquisa sintaxe, que estuda como as palavras formam frases. Orienta o Projeto Axioma.",
    photoSrc: "/images/equipe/cilene-rodrigues.jpg",
    photoAlt: "Retrato de Profª Cilene Rodrigues, orientação acadêmica do Projeto Axioma.",
    initials: "CR",
    accent: "primary",
  },
  {
    id: "coord-vinicius-ramos",
    name: "Prof. Vinicius Ramos",
    role: "Consultoria científica e pedagógica · IMPA e IMPA Tech",
    group: "coordenacao",
    bio: "Matemático, pesquisador do IMPA e professor do IMPA Tech. Usa geometria simplética para estudar problemas de bilhar e já foi professor visitante no Institute for Advanced Study, em Princeton. É consultor científico e pedagógico do Axioma.",
    photoSrc: "/images/equipe/vinicius-ramos.jpg",
    photoAlt: "Retrato de Prof. Vinicius Ramos, consultor científico do Projeto Axioma.",
    initials: "VR",
    accent: "secondary",
  },

  // Equipe fundadora (espaços preparados para preenchimento posterior)
  {
    id: "fund-cofundadores",
    name: "Cofundadores",
    role: "Criação do projeto · A definir",
    group: "fundadores",
    bio: "Espaço reservado para foto e apresentação de quem fundou o Projeto Axioma.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato dos cofundadores do Projeto Axioma.",
    initials: "CO",
    accent: "fisica",
    isPlaceholder: true,
  },
  {
    id: "fund-pioneiros",
    name: "Pioneiros",
    role: "Primeiras turmas · A definir",
    group: "fundadores",
    bio: "Espaço reservado para foto e apresentação de quem ajudou a estruturar o projeto desde o início.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato dos pioneiros do Projeto Axioma.",
    initials: "PI",
    accent: "dados",
    isPlaceholder: true,
  },

  // Docentes e monitores (espaços reservados, ver acima).
  ...EQUIPE_DOS_LONGOS,
  ...EQUIPE_DOS_MINICURSOS,

  // Organização (espaços preparados para preenchimento posterior)
  {
    id: "org-coordenacao-discente",
    name: "Coordenação discente",
    role: "Organização geral · A definir",
    group: "organizacao",
    bio: "Espaço reservado para apresentação dos estudantes responsáveis pela articulação geral do projeto no ciclo.",
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato da coordenação discente.",
    initials: "CD",
    accent: "primary",
    isPlaceholder: true,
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
    isPlaceholder: true,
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
    isPlaceholder: true,
  },

  // Ex-membros (espaços preparados para preenchimento posterior).
  // `participation` ordena a lista (maior primeiro) e não aparece no site.
  {
    id: "ex-membro-1",
    name: "Ex-membro",
    role: "Edições anteriores · A definir",
    group: "ex_membros",
    bio: "Espaço reservado para foto e nome de quem já fez parte do projeto.",
    contribution: "Espaço reservado para o que a pessoa fez no Axioma.",
    participation: 2,
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato de ex-membro do Projeto Axioma.",
    initials: "EX",
    accent: "computacao",
    isPlaceholder: true,
  },
  {
    id: "ex-membro-2",
    name: "Ex-membro",
    role: "Edições anteriores · A definir",
    group: "ex_membros",
    bio: "Espaço reservado para foto e nome de quem já fez parte do projeto.",
    contribution: "Espaço reservado para o que a pessoa fez no Axioma.",
    participation: 1,
    photoSrc: null,
    photoAlt: "Espaço reservado para retrato de ex-membro do Projeto Axioma.",
    initials: "EX",
    accent: "primary",
    isPlaceholder: true,
  },
];
