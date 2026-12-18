/**
 * Faixas da nota de abstração (0 a 10) dos cursos, com a cor de cada uma.
 * As cores ficam na peça e na barrinha; o número e o texto usam a tinta escura.
 * Os nomes de classe aparecem por inteiro para o Tailwind encontrá-los.
 */
export interface FaixaDeAbstracao {
  id: "abstrato" | "intermediario" | "aplicado";
  rotulo: string;
  intervalo: string;
  /** Cor da peça do logo (`currentColor`). */
  corPeca: string;
  /** Cor dos segmentos preenchidos da barra. */
  corBarra: string;
}

export const FAIXAS_DE_ABSTRACAO: FaixaDeAbstracao[] = [
  {
    id: "abstrato",
    rotulo: "Muito abstrato",
    intervalo: "8 a 10",
    corPeca: "text-fisica",
    corBarra: "bg-fisica",
  },
  {
    id: "intermediario",
    rotulo: "Intermediário",
    intervalo: "5 a 7",
    corPeca: "text-secondary",
    corBarra: "bg-secondary",
  },
  {
    id: "aplicado",
    rotulo: "Mais aplicado",
    intervalo: "0 a 4",
    corPeca: "text-computacao",
    corBarra: "bg-computacao",
  },
];

export function faixaDeAbstracao(nota: number): FaixaDeAbstracao {
  if (nota >= 8) return FAIXAS_DE_ABSTRACAO[0];
  if (nota >= 5) return FAIXAS_DE_ABSTRACAO[1];
  return FAIXAS_DE_ABSTRACAO[2];
}
