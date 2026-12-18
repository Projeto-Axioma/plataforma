"use client";

import { MotionConfig, motion } from "framer-motion";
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

const FILEIRA = {
  oculta: {},
  visivel: { transition: { staggerChildren: 0.06 } },
};

const PECA = {
  oculta: { opacity: 0, y: 14 },
  visivel: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: [0.16, 1, 0.3, 1] as const },
  },
};

interface FrisoProps {
  variante?: number;
  className?: string;
}

export default function Friso({ variante = 0, className = "" }: FrisoProps) {
  const itens = VARIANTES[variante % VARIANTES.length];
  return (
    // reducedMotion="user": com movimento reduzido as peças só aparecem, sem deslocar.
    <MotionConfig reducedMotion="user">
      <motion.div
        aria-hidden="true"
        className={`flex items-end gap-2 ${className}`}
        variants={FILEIRA}
        initial="oculta"
        whileInView="visivel"
        viewport={{ once: true, margin: "0px 0px -8% 0px" }}
      >
        {itens.map((item, index) => (
          <motion.span
            key={`${item.forma}-${index}`}
            variants={PECA}
            className="inline-flex shrink-0"
          >
            <Peca
              forma={item.forma}
              giro={item.giro}
              className={`${TAMANHO[item.forma]} ${item.cor}`}
            />
          </motion.span>
        ))}
      </motion.div>
    </MotionConfig>
  );
}
