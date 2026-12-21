import { PHASE_PRODUCTION_BUILD } from "next/constants";
import { TEAM_MEMBERS } from "@/config/team";
import { COURSES_CATALOG } from "@/data/courses";
import { getApiBaseUrl, type TeamProfilePublic } from "@/lib/api";
import { safeHttpUrl } from "@/lib/safe-url";
import type { MediaAccent, TeamGroup, TeamMember } from "@/types";

/** Mesmo valor de `revalidate` em app/equipe/page.tsx. */
export const TEAM_REVALIDATE_SECONDS = 60;

const ACCENT_CYCLE: MediaAccent[] = [
  "primary",
  "secondary",
  "computacao",
  "dados",
  "fisica",
];

const TITLE_WORDS = new Set(["prof", "prof.", "profa", "profª", "dr", "dr.", "dra", "dra."]);

function initialsOf(name: string): string {
  const words = name
    .split(/\s+/)
    .filter((word) => word && !TITLE_WORDS.has(word.toLowerCase()));
  if (words.length === 0) return "AX";
  const first = words[0][0] ?? "";
  const last = words.length > 1 ? (words[words.length - 1][0] ?? "") : "";
  return (first + last).toUpperCase();
}

/**
 * Origem da API vista pelo servidor do Next (mesma regra do proxy em
 * next.config.ts). No navegador, as chamadas passam por /api/backend.
 */
function getServerApiOrigin(): string | null {
  const configured =
    process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL;
  if (configured) return configured.replace(/\/+$/, "");
  if (process.env.NODE_ENV === "production") return null;
  return "http://localhost:5001";
}

function semAcento(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

/**
 * Perfis da seção "professores": se o título ou os papéis citam um curso do
 * catálogo, a pessoa vai para a frente dele (cursos longos ou minicursos),
 * como docente ou monitor. Sem curso reconhecível, fica em "professores".
 * O curso de nome mais longo ganha ("Probabilidade e Martingais" antes de
 * "Probabilidade").
 */
function frenteDoProfessor(
  profile: TeamProfilePublic,
): Pick<TeamMember, "group" | "course" | "duty"> {
  const texto = semAcento([profile.headline, ...profile.roles].join(" "));
  const curso =
    [...COURSES_CATALOG]
      .sort((a, b) => b.title.length - a.title.length)
      .find((c) => texto.includes(semAcento(c.title))) ??
    (texto.includes("calculo e probabilidade") ||
      texto.includes("calculo com probabilidade")
      ? COURSES_CATALOG.find((c) => c.slug === "calculo-com-probabilidade")
      : undefined);
  if (!curso) return { group: "professores" };
  return {
    group: curso.modality === "extensivo" ? "cursos-longos" : "minicursos",
    course: curso.slug,
    duty: texto.includes("monitor") ? "monitor" : "docente",
  };
}

/** Cargo que a API mostra para quem marcou "fundador(a)" no formulário da equipe. */
const CARGO_FUNDACAO = "Fundação do projeto";

/**
 * Papel de cada pessoa da equipe fundadora, mostrado no cartão no lugar das
 * funções. A chave é o primeiro nome, sem acento e em minúsculas. Quem é da
 * equipe fundadora e não está aqui aparece só como "Equipe fundadora".
 */
const PAPEL_NA_FUNDACAO: Record<string, string> = {
  theo: "Cofundador",
};

/**
 * Perfis (pelo slug) que fazem parte da equipe fundadora mesmo sem ter marcado
 * "fundador(a)" no formulário da equipe.
 */
const FUNDADORES_SEM_MARCACAO = new Set(["jose-duarte"]);

function eDaFundacao(profile: TeamProfilePublic): boolean {
  return (
    profile.roles.includes(CARGO_FUNDACAO) ||
    FUNDADORES_SEM_MARCACAO.has(profile.slug)
  );
}

function periodoDoPerfil(periods: string[]): string {
  if (periods.length === 0) return "";
  return periods.length === 1 ? periods[0] : `${periods[0]} a ${periods[periods.length - 1]}`;
}

function cargoNaFundacao(profile: TeamProfilePublic): string {
  const primeiroNome = semAcento(profile.display_name.trim().split(/\s+/)[0] ?? "");
  const papel = PAPEL_NA_FUNDACAO[primeiroNome] ?? "Equipe fundadora";
  const periodo = periodoDoPerfil(profile.periods);
  return periodo ? `${papel} · ${periodo}` : papel;
}

/**
 * Quem ajudou a fundar o projeto aparece em "Equipe fundadora", mesmo que hoje
 * dê aulas ou já tenha saído da equipe. Os demais seguem a seção escolhida
 * pelos ADMs.
 */
function grupoDoPerfil(
  profile: TeamProfilePublic,
): Pick<TeamMember, "group" | "course" | "duty"> {
  if (eDaFundacao(profile)) return { group: "fundadores" };
  if (profile.section === "professores") return frenteDoProfessor(profile);
  return { group: profile.section as TeamGroup };
}

export function profileToMember(
  profile: TeamProfilePublic,
  index: number,
): TeamMember {
  // Caminho relativo pelo proxy /api/backend; os componentes usam `unoptimized`
  // porque a API já entrega JPEGs reduzidos (<=960 px) com cache imutável.
  const photo = (path: string | null) => (path ? `${getApiBaseUrl()}${path}` : null);
  const summary = profile.axioma_bio || profile.current_bio;
  return {
    id: profile.slug,
    name: profile.display_name,
    role: eDaFundacao(profile)
      ? cargoNaFundacao(profile)
      : profile.headline,
    ...grupoDoPerfil(profile),
    bio: summary,
    photoSrc: photo(profile.photo_institutional_path),
    photoAlt: `Foto de ${profile.display_name}`,
    initials: initialsOf(profile.display_name),
    accent: ACCENT_CYCLE[index % ACCENT_CYCLE.length],
    axiomaBio: profile.axioma_bio,
    currentBio: profile.current_bio,
    roles: profile.roles,
    periods: profile.periods,
    portfolioUrl: safeHttpUrl(profile.portfolio_url),
    casualPhotoSrc: photo(profile.photo_casual_path),
  };
}

/**
 * Sem a API (build, desenvolvimento local), a página usa config/team.ts.
 * Em produção, um erro faz o Next manter a última versão boa da página e
 * tentar de novo na visita seguinte, em vez de trocar os perfis pelos
 * espaços reservados enquanto a API acorda.
 */
function canFallBackToConfig(): boolean {
  return (
    process.env.NEXT_PHASE === PHASE_PRODUCTION_BUILD ||
    process.env.NODE_ENV !== "production"
  );
}

/**
 * Perfis publicados pela API, com os da configuração como reserva.
 *
 * Sem perfis publicados, a página mostra o conteúdo de config/team.ts. Com
 * perfis na API, os espaços reservados somem, e quem está na configuração só
 * aparece nas seções que a API ainda não preencheu.
 */
export async function getTeamMembers(): Promise<TeamMember[]> {
  const apiOrigin = getServerApiOrigin();
  if (!apiOrigin) return TEAM_MEMBERS;

  let profiles: TeamProfilePublic[];
  try {
    const response = await fetch(`${apiOrigin}/api/v1/equipe`, {
      next: { revalidate: TEAM_REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok) {
      throw new Error(`A API de perfis respondeu ${response.status}.`);
    }
    const payload: unknown = await response.json();
    if (!Array.isArray(payload)) {
      throw new Error("A API de perfis devolveu um formato inesperado.");
    }
    profiles = payload as TeamProfilePublic[];
  } catch (error) {
    if (canFallBackToConfig()) return TEAM_MEMBERS;
    throw error;
  }
  if (profiles.length === 0) return TEAM_MEMBERS;

  const fromApi = profiles.map((profile, index) => profileToMember(profile, index));
  const groupsFromApi = new Set<TeamGroup>([
    ...profiles.map((profile) => profile.section as TeamGroup),
    ...fromApi.map((member) => member.group),
  ]);
  const fromConfig = TEAM_MEMBERS.filter(
    (member) => !member.isPlaceholder && !groupsFromApi.has(member.group),
  );
  return [...fromConfig, ...fromApi];
}
