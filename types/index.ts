export type MediaAccent =
  | "primary"
  | "secondary"
  | "computacao"
  | "dados"
  | "fisica";

export type RegistrationStatus = "aberto" | "em_breve" | "encerrado";

export interface EditionConfig {
  editionLabel: string;
  registrationStatus: RegistrationStatus;
  registrationBadge: string;
  scheduleSummary: string;
  vacanciesSummary: string;
  vacanciesDetail: string;
  email: string;
  impaTechUrl: string;
  location: {
    institution: string;
    campus: string;
    street: string;
    neighborhood: string;
    cityState: string;
    mapsUrl: string;
  };
  coordination: {
    orientation: string;
    scientificConsultancy: string;
  };
  copyrightYear: number;
}

export type MediaSlotId =
  | "hero"
  | "about"
  | "carousel-1"
  | "carousel-2"
  | "carousel-3"
  | "gallery-1"
  | "gallery-2"
  | "gallery-3"
  | "gallery-4";

export interface MediaSlot {
  id: MediaSlotId;
  slotCode: string;
  title: string;
  caption: string;
  alt: string;
  src: string | null;
  targetPath: string;
  driveFolder: string;
  accent: MediaAccent;
}

export type CourseModality = "extensivo" | "minicurso";

export type CourseArea =
  | "Álgebra e Números"
  | "Análise e Cálculo"
  | "Geometria"
  | "Combinatória e Probabilidade"
  | "Fundamentos";

export interface CourseItem {
  slug: string;
  repoFolder: string;
  title: string;
  modality: CourseModality;
  area: CourseArea;
  summary: string;
  accent: MediaAccent;
  /** Inteiro de 0 (muito aplicado) a 10 (muito abstrato), em comparação com os outros cursos. */
  abstraction: number;
  /** Por que o curso é bom para o aluno e por que é mais teórico ou mais aplicado. */
  abstractionNote: string;
}

export interface SyncRequirement {
  id: string;
  label: string;
  detail: string;
}

export interface CourseCatalogResult {
  courses: CourseItem[];
  source: "static" | "github";
  repoName: string;
  syncRequirements: SyncRequirement[];
}

/** Um trecho da grade: um minicurso (ou a abertura, ou uma avaliação) em sábados seguidos. */
export interface ScheduleBlock {
  kind: "minicurso" | "abertura" | "avaliacao";
  /** `slug` do minicurso em `data/courses.ts`; ausente em abertura e avaliação. */
  slug?: string;
  /** Rótulo de abertura e avaliação. */
  label?: string;
  /** Primeiro e último sábado do trecho, em ISO (AAAA-MM-DD). */
  start: string;
  end: string;
  /** Há duas aulas por sábado; a linha diz em qual delas o trecho acontece. */
  row: 0 | 1;
}

export interface MinicoursePeriod {
  id: string;
  title: string;
  cycleLabel: string;
  monthsLabel: string;
  /** Primeiro sábado da grade e número de sábados. */
  firstSaturday: string;
  saturdays: number;
  /** Sábados (ISO) sem aula nem teste, que a grade ignora. Contam em `saturdays`. */
  skippedSaturdays?: string[];
  note?: string;
  blocks: ScheduleBlock[];
}

export type CarouselSlide =
  | {
      kind: "photo";
      id: string;
      eyebrow: string;
      title: string;
      description: string;
      mediaSlot: MediaSlot;
      ctaLabel?: string;
      ctaHref?: string;
    }
  | {
      kind: "info";
      id: string;
      eyebrow: string;
      title: string;
      description: string;
      accent: MediaAccent;
      metrics: Array<{ label: string; value: string }>;
      highlights: string[];
      ctaLabel?: string;
      ctaHref?: string;
    };

export interface HowItWorksItem {
  number: string;
  title: string;
  description: string;
  detail: string;
  accent: MediaAccent;
}

export interface SelectionStep {
  number: number;
  title: string;
  description: string;
  note: string;
}

/**
 * Frentes da página Equipe. As cinco primeiras são as seções que a API de
 * perfis conhece (`TeamSection` em lib/api.ts). "cursos-longos" e "minicursos"
 * são só de exibição: os docentes e monitores com curso definido vão para elas
 * (ver lib/team.ts); quem a API marca como "professores" sem curso fica em
 * "professores".
 */
export type TeamGroup =
  | "coordenacao"
  | "professores"
  | "organizacao"
  | "fundadores"
  | "ex_membros"
  | "cursos-longos"
  | "minicursos";

export interface TeamGroupMeta {
  id: TeamGroup;
  number: string;
  label: string;
  description: string;
}

export interface TeamMember {
  id: string;
  name: string;
  role: string;
  /** Docentes e monitores: o curso (`slug` de `data/courses.ts`), quando há um. */
  course?: string;
  /** Docentes e monitores: a função no curso. */
  duty?: "docente" | "monitor";
  group: TeamGroup;
  bio: string;
  photoSrc: string | null;
  photoAlt: string;
  initials: string;
  accent: MediaAccent;
  /** Espaço reservado em config/team.ts, sem pessoa real. Some quando a API tem perfis. */
  isPlaceholder?: boolean;
  /** Campos dos perfis publicados pela API (perfil ampliado). */
  axiomaBio?: string;
  currentBio?: string;
  roles?: string[];
  periods?: string[];
  portfolioUrl?: string | null;
  casualPhotoSrc?: string | null;
  /** Ex-membros: o que a pessoa fez no projeto. */
  contribution?: string;
  /** Ex-membros: peso da participação; a lista sai em ordem decrescente. Não aparece na tela. */
  participation?: number;
}

/** Marco da linha do tempo "Nossa história" (ver `data/historia.ts`). */
export interface HistoriaMarco {
  id: string;
  /** Quando aconteceu, como aparece na página. Ex.: "Outubro de 2025". */
  quando: string;
  titulo: string;
  texto: string;
  accent: MediaAccent;
  /** Marca o marco que ainda vai acontecer. */
  proximo?: boolean;
  /** Foto do marco. Com `src: null`, a página mostra um espaço reservado. */
  imagem: HistoriaImagem;
}

/** Foto de um marco da história. */
export interface HistoriaImagem {
  /** Caminho em `public/`, por exemplo "/images/historia/piloto.jpg". */
  src: string | null;
  /** Descrição da foto para leitores de tela. */
  alt: string;
  /** Legenda curta embaixo da foto. */
  legenda: string;
}

/** Número em destaque do bloco "O que já fizemos". */
export interface HistoriaNumero {
  id: string;
  valor: string;
  rotulo: string;
  detalhe: string;
  accent: MediaAccent;
}
