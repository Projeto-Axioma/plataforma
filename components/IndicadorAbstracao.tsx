"use client";

import { useId, useLayoutEffect, useRef, useState } from "react";
import { faixaDeAbstracao } from "@/components/abstracao-faixas";

interface IndicadorAbstracaoProps {
  curso: string;
  nota: number;
  explicacao: string;
}

type Abertura = "ponteiro" | "teclado" | "fixa" | null;

/** O balão continua ancorado ao botão ao rolar. Só recalcula ao abrir ou redimensionar. */
function posicionar(raiz: HTMLElement, balao: HTMLElement) {
  const margem = 16;
  const caixa = raiz.getBoundingClientRect();
  const tela = document.documentElement;
  const direita = tela.clientWidth - margem - balao.offsetWidth;
  const esquerda = Math.max(margem, Math.min(caixa.left, direita));
  const abaixo = tela.clientHeight - caixa.bottom;
  const acima = caixa.top - parseFloat(getComputedStyle(tela).scrollPaddingTop);
  const subir = abaixo < balao.offsetHeight && acima > abaixo;

  balao.style.left = `${esquerda - caixa.left}px`;
  balao.style.bottom = subir ? "100%" : "auto";
  balao.style.top = subir ? "auto" : "100%";
}

export default function IndicadorAbstracao({
  curso,
  nota,
  explicacao,
}: IndicadorAbstracaoProps) {
  const faixa = faixaDeAbstracao(nota);
  const id = useId();
  const raiz = useRef<HTMLDivElement>(null);
  const balao = useRef<HTMLParagraphElement>(null);
  const [abertura, definirAbertura] = useState<Abertura>(null);
  const aberto = abertura !== null;

  useLayoutEffect(() => {
    const grupo = raiz.current;
    const dica = balao.current;
    if (!aberto || !grupo || !dica) return;

    const atualizar = () => posicionar(grupo, dica);
    const aoTeclar = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") definirAbertura(null);
    };
    const aoApontar = (evento: PointerEvent) => {
      if (!grupo.contains(evento.target as Node)) definirAbertura(null);
    };
    atualizar();
    window.addEventListener("resize", atualizar);
    document.addEventListener("keydown", aoTeclar);
    document.addEventListener("pointerdown", aoApontar);
    return () => {
      window.removeEventListener("resize", atualizar);
      document.removeEventListener("keydown", aoTeclar);
      document.removeEventListener("pointerdown", aoApontar);
    };
  }, [aberto]);

  return (
    <div
      ref={raiz}
      className="indicador-abstracao relative w-fit max-w-full"
      onPointerEnter={(evento) => {
        if (evento.pointerType === "mouse" && !aberto)
          definirAbertura("ponteiro");
      }}
      onPointerLeave={() => {
        if (abertura === "ponteiro") definirAbertura(null);
      }}
    >
      <button
        type="button"
        aria-describedby={id}
        onClick={() => definirAbertura(abertura === "fixa" ? null : "fixa")}
        onFocus={(evento) => {
          if (evento.currentTarget.matches(":focus-visible"))
            definirAbertura("teclado");
        }}
        onBlur={() => definirAbertura(null)}
        className="inline-flex min-h-11 max-w-full cursor-help flex-wrap items-center gap-x-2.5 text-left text-base"
      >
        <span className="underline decoration-dotted underline-offset-4">
          Abstração
        </span>
        <span className="font-display font-semibold tabular-nums">
          {nota}/10
        </span>
        <span className="sr-only"> em {curso}</span>
        <span aria-hidden="true" className="h-1 w-14 bg-secondary/20">
          <span
            className={`block h-full ${faixa.corBarra}`}
            style={{ width: `${nota * 10}%` }}
          />
        </span>
      </button>

      <p
        ref={balao}
        id={id}
        role="tooltip"
        className={`absolute z-30 w-[min(21rem,100vw-2rem)] py-2 ${aberto ? "" : "hidden"}`}
      >
        <span className="block rounded-tr-2xl bg-secondary p-4 text-white">
          <strong className="mb-1.5 block font-display font-semibold">
            {nota}/10, {faixa.rotulo.toLowerCase()}
          </strong>
          {explicacao}
        </span>
      </p>
    </div>
  );
}
