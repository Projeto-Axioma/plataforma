import { EDITION_CONFIG } from "@/config/edition";
import type { EditionPublic } from "@/lib/api";

export const PUBLIC_EDITION_REVALIDATE_SECONDS = 60;

export interface PublicEditionView {
  code: string;
  editionLabel: string;
  status: string;
  registrationOpen: boolean;
  examOpen: boolean;
  registrationBadge: string;
  vacanciesSummary: string;
  vacanciesDetail: string;
  scheduleSummary: string;
  examDurationMinutes: number;
  fromApi: boolean;
}

function getServerApiOrigin(): string | null {
  const configured =
    process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL;
  if (configured) return configured.replace(/\/+$/, "");
  if (process.env.NODE_ENV === "production") return null;
  return "http://localhost:5001";
}

export function getFallbackPublicEdition(): PublicEditionView {
  const code = EDITION_CONFIG.editionLabel.replace(/^Ciclo\s+/i, "").trim() || "2027.1";
  return {
    code,
    editionLabel: EDITION_CONFIG.editionLabel,
    status: EDITION_CONFIG.registrationStatus,
    registrationOpen: EDITION_CONFIG.registrationStatus === "aberto",
    examOpen: false,
    registrationBadge: EDITION_CONFIG.registrationBadge,
    vacanciesSummary: EDITION_CONFIG.vacanciesSummary,
    vacanciesDetail: EDITION_CONFIG.vacanciesDetail,
    scheduleSummary: EDITION_CONFIG.scheduleSummary,
    examDurationMinutes: 180,
    fromApi: false,
  };
}

function buildRegistrationBadge(ed: EditionPublic): string {
  if (ed.registration_open) return `Inscrições ${ed.code} abertas`;
  if (ed.exam_open) return `Prova seletiva ${ed.code} aberta`;
  if (ed.status === "em_andamento") return `Ciclo ${ed.code} em andamento`;
  if (ed.status === "encerrada") return `Ciclo ${ed.code} encerrado`;
  return `Inscrições ${ed.code} em breve`;
}

export async function getActivePublicEdition(): Promise<PublicEditionView> {
  const apiOrigin = getServerApiOrigin();
  if (!apiOrigin) return getFallbackPublicEdition();

  try {
    const response = await fetch(`${apiOrigin}/api/v1/editions`, {
      next: { revalidate: PUBLIC_EDITION_REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) return getFallbackPublicEdition();

    const payload: unknown = await response.json();
    if (!Array.isArray(payload) || payload.length === 0) {
      return getFallbackPublicEdition();
    }

    const ed = payload[0] as EditionPublic;
    if (!ed || typeof ed.code !== "string") {
      return getFallbackPublicEdition();
    }

    return {
      code: ed.code,
      editionLabel: `Ciclo ${ed.code}`,
      status: ed.status,
      registrationOpen: Boolean(ed.registration_open),
      examOpen: Boolean(ed.exam_open),
      registrationBadge: buildRegistrationBadge(ed),
      vacanciesSummary: `${ed.minicursos_vacancies} vagas em minicursos + ${ed.extensivo_vacancies_each} por curso longo`,
      vacanciesDetail: `${ed.minicursos_vacancies} vagas nos minicursos e ${ed.extensivo_vacancies_each} vagas em cada curso longo (com indicação de 1ª e 2ª opção para equilíbrio das turmas), além de vagas adicionais para reingressantes.`,
      scheduleSummary: `Encontros aos sábados, das 8h30 às 12h30 · Ciclo ${ed.code}`,
      examDurationMinutes: ed.exam_duration_minutes ?? 180,
      fromApi: true,
    };
  } catch {
    return getFallbackPublicEdition();
  }
}
