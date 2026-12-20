"use client";

import { useEffect, useRef, useState, type CSSProperties } from "react";
import Peca, { type FormaDaPeca } from "@/components/Peca";

/**
 * Fileira curta de peças do logo. Abre cada seção, no lugar do rótulo
 * numerado ("01 / O projeto"). As variantes mudam a ordem e as cores para
 * que duas seções vizinhas não repitam o mesmo desenho.
 * Quando a fileira entra na tela, as peças assentam uma a uma, uma vez só.
 */
interface ItemDoFriso {
  forma: FormaDaPeca;
  cor: string;
  giro?: 0 | 90 | 180 | 270;
}

const TAMANHO: Record<FormaDaPeca, string> = {
  semicirculo: "h-7 w-14",
  circulo: "h-7 w-7",
  quarto: "h-7 w-7",
  arco: "h-7 w-[1.4rem]",
  folha: "h-7 w-7",
  gota: "h-7 w-7",
};

const VARIANTES: ItemDoFriso[][] = [
  [
    { forma: "semicirculo", cor: "text-primary" },
    { forma: "circulo", cor: "text-fisica" },
    { forma: "quarto", cor: "text-secondary" },
    { forma: "semicirculo", cor: "text-dados" },
    { forma: "quarto", cor: "text-computacao", giro: 90 },
  ],
  [
    { forma: "quarto", cor: "text-secondary" },
    { forma: "semicirculo", cor: "text-computacao" },
    { forma: "circulo", cor: "text-dados" },
    { forma: "quarto", cor: "text-primary", giro: 90 },
    { forma: "semicirculo", cor: "text-fisica" },
  ],
  [
    { forma: "circulo", cor: "text-primary" },
    { forma: "quarto", cor: "text-dados", giro: 90 },
    { forma: "semicirculo", cor: "text-secondary" },
    { forma: "quarto", cor: "text-fisica" },
    { forma: "semicirculo", cor: "text-computacao" },
  ],
  [
    { forma: "semicirculo", cor: "text-dados" },
    { forma: "quarto", cor: "text-computacao" },
    { forma: "semicirculo", cor: "text-primary" },
    { forma: "circulo", cor: "text-secondary" },
    { forma: "quarto", cor: "text-fisica", giro: 90 },
  ],
];

interface FrisoProps {
  variante?: number;
  className?: string;
}

/*
 * A animação fica no CSS (`.friso` e `.friso-peca` em app/globals.css): cada
 * peça sobe 14 px e aparece em 0,5 s, uma a cada 60 ms. Aqui só se observa
 * quando a fileira entra na tela (uma vez, com a borda de baixo recuada 8%).
 * Com movimento reduzido as peças só aparecem, sem deslocar.
 */
export default function Friso({ variante = 0, className = "" }: FrisoProps) {
  const itens = VARIANTES[variante % VARIANTES.length];
  const ref = useRef<HTMLDivElement>(null);
  const [visivel, setVisivel] = useState(false);

  useEffect(() => {
    const fileira = ref.current;
    if (!fileira) return;
    const observador = new IntersectionObserver(
      (entradas) => {
        if (entradas.some((entrada) => entrada.isIntersecting)) {
          setVisivel(true);
          observador.disconnect();
        }
      },
      { rootMargin: "0px 0px -8% 0px" },
    );
    observador.observe(fileira);
    return () => observador.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      aria-hidden="true"
      data-visivel={visivel ? "" : undefined}
      className={`friso flex items-end gap-2 ${className}`}
    >
      {itens.map((item, index) => (
        <span
          key={`${item.forma}-${index}`}
          className="friso-peca inline-flex shrink-0"
          style={{ "--i": index } as CSSProperties}
        >
          <Peca
            forma={item.forma}
            giro={item.giro}
            className={`${TAMANHO[item.forma]} ${item.cor}`}
          />
        </span>
      ))}
    </div>
  );
}
