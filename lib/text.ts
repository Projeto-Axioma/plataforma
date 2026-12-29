/** Números, contagens e listas como se escrevem em português. */

const NUMBER = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

const LIST = new Intl.ListFormat("pt-BR");

/** 8.5 -> "8,5". */
export function numberText(value: number): string {
  return NUMBER.format(value);
}

/** (1, "aluno", "alunos") -> "1 aluno". */
export function countText(
  value: number,
  singular: string,
  plural: string,
): string {
  // Como na fala: 0,5 ponto, 1,5 ponto, 2 pontos.
  return `${numberText(value)} ${value > 0 && value < 2 ? singular : plural}`;
}

/** ["1", "3", "5"] -> "1, 3 e 5". */
export function listText(items: string[]): string {
  return LIST.format(items);
}
