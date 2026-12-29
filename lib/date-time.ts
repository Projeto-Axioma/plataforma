const DATE_TIME = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

/** "28/12/2026 às 19:43", no horário de Brasília. */
export function dateTimeText(iso: string): string {
  return DATE_TIME.format(new Date(iso)).replace(", ", " às ");
}

const LONG_DATE = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "long",
  timeZone: "America/Sao_Paulo",
});

/** "28 de dezembro de 2026", no horário de Brasília. */
export function longDateText(iso: string): string {
  return LONG_DATE.format(new Date(iso));
}

/** Data sem hora, como a de uma aula: "2027-03-13" -> "13/03/2027". */
export function dateText(isoDate: string): string {
  return isoDate.split("-").reverse().join("/");
}

/** 90 -> "1 hora e 30 minutos". */
export function durationText(totalMinutes: number): string {
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  const parts = [];
  if (hours > 0) parts.push(hours === 1 ? "1 hora" : `${hours} horas`);
  if (minutes > 0)
    parts.push(minutes === 1 ? "1 minuto" : `${minutes} minutos`);
  return parts.join(" e ");
}

/** ISO 8601 -> valor de <input type="datetime-local"> no fuso do navegador. */
export function toLocalInputValue(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Valor de <input type="datetime-local"> -> ISO 8601 com fuso (UTC), ou null. */
export function fromLocalInputValue(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}
