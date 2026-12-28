import type { EditionPublic } from "@/lib/api";
import type { EditionConfig } from "@/types";

type EditionState = Pick<
  EditionPublic,
  "code" | "status" | "registration_open" | "registration_closed_at" | "exam_open"
>;
type OpeningConfig = Pick<EditionConfig, "editionLabel" | "registrationOpensOn">;

/** "2027-01-05" vira "5 de janeiro". */
function dayInWords(isoDate: string): string {
  const date = new Date(`${isoDate}T00:00:00Z`);
  const month = new Intl.DateTimeFormat("pt-BR", {
    month: "long",
    timeZone: "UTC",
  }).format(date);
  const day = date.getUTCDate();
  return `${day === 1 ? "1º" : day} de ${month}`;
}

/** Selo de antes da abertura. O \u00a0 mantém "a partir" na mesma linha. */
export function openingBadge(code: string, opensOn: string): string {
  return `Inscrições ${code} a\u00a0partir de ${dayInWords(opensOn)}`;
}

/**
 * As inscrições já abriram ao público e foram encerradas? Um encerramento anterior ao
 * dia anunciado é teste no painel: não conta, e o selo continua com a data de abertura.
 */
function registrationEnded(ed: EditionState, config: OpeningConfig): boolean {
  if (ed.registration_open || !ed.registration_closed_at) return false;
  if (`Ciclo ${ed.code}` !== config.editionLabel) return true;
  const opening = Date.parse(`${config.registrationOpensOn}T00:00:00-03:00`);
  return Date.parse(ed.registration_closed_at) >= opening;
}

export function buildRegistrationBadge(
  ed: EditionState,
  config: OpeningConfig,
): string {
  if (ed.registration_open) return `Inscrições ${ed.code} abertas`;
  if (ed.exam_open) return `Prova seletiva ${ed.code} aberta`;
  if (ed.status === "em_andamento") return `Ciclo ${ed.code} em andamento`;
  if (ed.status === "encerrada") return `Ciclo ${ed.code} encerrado`;
  if (registrationEnded(ed, config)) return `Inscrições ${ed.code} encerradas`;
  // A API não guarda a data de abertura das inscrições: ela fica em config/edition.ts.
  if (`Ciclo ${ed.code}` === config.editionLabel) {
    return openingBadge(ed.code, config.registrationOpensOn);
  }
  return `Inscrições ${ed.code} em breve`;
}
