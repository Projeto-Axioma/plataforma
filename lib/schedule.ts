import type { MinicoursePeriod } from "@/types";

const DIA_MS = 24 * 60 * 60 * 1000;

const MESES = [
  "janeiro",
  "fevereiro",
  "março",
  "abril",
  "maio",
  "junho",
  "julho",
  "agosto",
  "setembro",
  "outubro",
  "novembro",
  "dezembro",
];

function paraData(iso: string): Date {
  return new Date(`${iso}T00:00:00Z`);
}

/** Sábados pulados do período, como datas. */
function puladosDe(period: MinicoursePeriod): Date[] {
  return (period.skippedSaturdays ?? []).map(paraData);
}

/**
 * Índice do sábado dentro da grade do período (0 = primeiro sábado).
 * Os sábados pulados não ocupam coluna: não entram na contagem.
 */
export function saturdayIndex(period: MinicoursePeriod, iso: string): number {
  const alvo = paraData(iso).getTime();
  const semanas = Math.round(
    (alvo - paraData(period.firstSaturday).getTime()) / (7 * DIA_MS),
  );
  const pulosAntes = puladosDe(period).filter(
    (dia) => dia.getTime() < alvo,
  ).length;
  return semanas - pulosAntes;
}

/** Sábados do período que entram na grade, na ordem (sem os pulados). */
export function saturdaysOf(period: MinicoursePeriod): Date[] {
  const inicio = paraData(period.firstSaturday).getTime();
  const pulados = new Set(puladosDe(period).map((dia) => dia.getTime()));
  return Array.from(
    { length: period.saturdays },
    (_, i) => new Date(inicio + i * 7 * DIA_MS),
  ).filter((sabado) => !pulados.has(sabado.getTime()));
}

/** Todos os sábados do período, inclusive os que ficam sem aula (cabeçalho do calendário). */
export function allSaturdaysOf(period: MinicoursePeriod): Date[] {
  const inicio = paraData(period.firstSaturday).getTime();
  return Array.from(
    { length: period.saturdays },
    (_, i) => new Date(inicio + i * 7 * DIA_MS),
  );
}

/** Meses do período, com quantos sábados cada um tem, contando todos (cabeçalho do calendário). */
export function monthsOf(
  period: MinicoursePeriod,
): Array<{ nome: string; sabados: number }> {
  const meses: Array<{ nome: string; sabados: number }> = [];
  for (const sabado of allSaturdaysOf(period)) {
    const nome = MESES[sabado.getUTCMonth()];
    const ultimo = meses[meses.length - 1];
    if (ultimo && ultimo.nome === nome) ultimo.sabados += 1;
    else meses.push({ nome, sabados: 1 });
  }
  return meses;
}

function porExtenso(data: Date, comMes: boolean): string {
  const dia = data.getUTCDate();
  return comMes ? `${dia} de ${MESES[data.getUTCMonth()]}` : `${dia}`;
}

function intervalo(inicio: Date, fim: Date): string {
  if (inicio.getTime() === fim.getTime()) return porExtenso(inicio, true);
  const mesmoMes = inicio.getUTCMonth() === fim.getUTCMonth();
  return `${porExtenso(inicio, !mesmoMes)} a ${porExtenso(fim, true)}`;
}

/** Minicursos do período, na ordem em que começam, sem repetição. */
export function minicoursesInOrder(period: MinicoursePeriod): string[] {
  const primeiros = new Map<string, { indice: number; linha: number }>();
  for (const bloco of period.blocks) {
    if (bloco.kind !== "minicurso" || !bloco.slug) continue;
    const indice = saturdayIndex(period, bloco.start);
    const atual = primeiros.get(bloco.slug);
    if (!atual || indice < atual.indice) {
      primeiros.set(bloco.slug, { indice, linha: bloco.row });
    }
  }
  return [...primeiros.entries()]
    .sort(
      (a, b) => a[1].indice - b[1].indice || a[1].linha - b[1].linha,
    )
    .map(([slug]) => slug);
}

/**
 * Datas de um minicurso no período, por extenso: "13 a 27 de março",
 * "3 de abril a 8 de maio", "23 de outubro e 6 de novembro".
 * Sábados seguidos viram um intervalo só, mesmo quando mudam de aula.
 */
export function datesOf(period: MinicoursePeriod, slug: string): string {
  const sabados = saturdaysOf(period);
  const indices = new Set<number>();
  for (const bloco of period.blocks) {
    if (bloco.slug !== slug) continue;
    const inicio = saturdayIndex(period, bloco.start);
    const fim = saturdayIndex(period, bloco.end);
    for (let i = inicio; i <= fim; i += 1) indices.add(i);
  }
  const ordenados = [...indices].sort((a, b) => a - b);
  const trechos: Array<[number, number]> = [];
  for (const i of ordenados) {
    const ultimo = trechos[trechos.length - 1];
    if (ultimo && i === ultimo[1] + 1) ultimo[1] = i;
    else trechos.push([i, i]);
  }
  const textos = trechos.map(([a, b]) => intervalo(sabados[a], sabados[b]));
  if (textos.length <= 1) return textos.join("");
  return `${textos.slice(0, -1).join(", ")} e ${textos[textos.length - 1]}`;
}
