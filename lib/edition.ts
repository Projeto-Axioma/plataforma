import { EDITION_CONFIG } from "@/config/edition";
import type { EditionPublic } from "@/lib/api";
import { buildRegistrationBadge, openingBadge } from "@/lib/edition-badge";

export const PUBLIC_EDITION_REVALIDATE_SECONDS = 60;

export interface PublicEditionView {
  code: string;
  editionLabel: string;
  status: string;
  registrationOpen: boolean;
  examOpen: boolean;
  registrationBadge: string;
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
    registrationBadge: openingBadge(code, EDITION_CONFIG.registrationOpensOn),
    vacanciesDetail: EDITION_CONFIG.vacanciesDetail,
    scheduleSummary: EDITION_CONFIG.scheduleSummary,
    examDurationMinutes: 180,
    fromApi: false,
  };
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
      registrationBadge: buildRegistrationBadge(ed, EDITION_CONFIG),
      vacanciesDetail: `São ${ed.minicursos_vacancies} vagas nos minicursos e ${ed.extensivo_vacancies_each} em cada curso longo. Há vagas adicionais para quem já participou do Axioma.`,
      scheduleSummary: "Encontros aos sábados, das 8h30 às 12h30.",
      examDurationMinutes: ed.exam_duration_minutes ?? 180,
      fromApi: true,
    };
  } catch {
    return getFallbackPublicEdition();
  }
}
