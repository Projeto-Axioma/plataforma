import type { CSSProperties } from "react";

/**
 * Peças do logo do Axioma, usadas no lugar de ícones genéricos.
 * Cada peça tem um papel fixo no site:
 *  - quarto de círculo: marcador de lista
 *  - arco: número de etapa
 *  - semicírculo: divisor de seção, em fileira com as outras peças
 *  - círculo: ponto de destaque
 *  - folha: um só canto arredondado (botões e campos usam a mesma lógica)
 *  - gota: recorte de fotos, com um canto reto
 * A cor vem de `currentColor`: use uma classe `text-*` dos tokens do tema.
 */
export type FormaDaPeca =
  | "quarto"
  | "arco"
  | "semicirculo"
  | "circulo"
  | "folha"
  | "gota";

const FORMAS: Record<FormaDaPeca, { viewBox: string; d: string }> = {
  quarto: { viewBox: "0 0 100 100", d: "M0 100A100 100 0 0 1 100 0V100Z" },
  arco: { viewBox: "0 0 80 100", d: "M0 100V40A40 40 0 0 1 80 40V100Z" },
  semicirculo: { viewBox: "0 0 100 50", d: "M0 50A50 50 0 0 1 100 50Z" },
  circulo: {
    viewBox: "0 0 100 100",
    d: "M50 0A50 50 0 1 1 50 100A50 50 0 1 1 50 0Z",
  },
  folha: {
    viewBox: "0 0 100 100",
    d: "M0 100A100 100 0 0 1 100 0A100 100 0 0 1 0 100Z",
  },
  gota: { viewBox: "0 0 100 100", d: "M50 0H100V50A50 50 0 1 1 50 0Z" },
};

interface PecaProps {
  forma: FormaDaPeca;
  className?: string;
  /** Giro em graus, no sentido horário. */
  giro?: 0 | 90 | 180 | 270;
  style?: CSSProperties;
}

export default function Peca({ forma, className, giro = 0, style }: PecaProps) {
  const { viewBox, d } = FORMAS[forma];
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox={viewBox}
      fill="currentColor"
      className={className}
      style={giro ? { ...style, transform: `rotate(${giro}deg)` } : style}
    >
      <path d={d} />
    </svg>
  );
}
