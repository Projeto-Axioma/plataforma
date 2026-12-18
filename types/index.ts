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

export type TeamGroup =
  | "coordenacao"
  | "professores"
  | "organizacao"
  | "fundadores"
  | "ex_membros";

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
  group: TeamGroup;
  bio: string;
  photoSrc: string | null;
  photoAlt: string;
  initials: string;
  accent: MediaAccent;
  /** Espaço reservado em config/team.ts, sem pessoa real. Some quando a API tem perfis. */
  isPlaceholder?: boolean;
  /** Campos dos perfis publicados pela API (página Equipe, botão "Ver bio"). */
  axiomaBio?: string;
  currentBio?: string;
  roles?: string[];
  periods?: string[];
  portfolioUrl?: string | null;
  casualPhotoSrc?: string | null;
}
