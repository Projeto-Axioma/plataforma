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

/** Começo do dia da abertura em Brasília; nulo se o config é de outra edição. */
function openingTime(ed: EditionState, config: OpeningConfig): number | null {
  return `Ciclo ${ed.code}` === config.editionLabel
    ? Date.parse(`${config.registrationOpensOn}T00:00:00-03:00`)
    : null;
}

/**
 * As inscrições já abriram ao público e foram encerradas? Um encerramento anterior ao
 * dia anunciado é teste no painel: não conta, e o selo continua com a data de abertura.
 */
function registrationEnded(ed: EditionState, config: OpeningConfig): boolean {
  if (ed.registration_open || !ed.registration_closed_at) return false;
  const opening = openingTime(ed, config);
  return opening === null || Date.parse(ed.registration_closed_at) >= opening;
}

export type RegistrationPhase = "aberta" | "em_breve" | "encerrada";

/** Fase das inscrições. Com a prova aberta ou o ciclo iniciado, elas já passaram. */
export function registrationPhase(
  ed: EditionState,
  config: OpeningConfig,
): RegistrationPhase {
  if (ed.registration_open) return "aberta";
  const ended =
    ed.exam_open ||
    ed.status === "em_andamento" ||
    ed.status === "encerrada" ||
    registrationEnded(ed, config);
  return ended ? "encerrada" : "em_breve";
}

/** Frase do formulário de inscrição enquanto ele não aceita envio. */
export function closedRegistrationNotice(
  ed: EditionState,
  config: OpeningConfig,
  now = Date.now(),
): string {
  const label = `As inscrições do Ciclo ${ed.code}`;
  if (registrationPhase(ed, config) === "encerrada") {
    return `${label} estão encerradas.`;
  }
  const opening = openingTime(ed, config);
  // No dia anunciado, quem abre é um ADM no painel: até lá, a data já não serve.
  return opening !== null && now < opening
    ? `${label} abrem em ${dayInWords(config.registrationOpensOn)}.`
    : `${label} ainda não abriram.`;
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
