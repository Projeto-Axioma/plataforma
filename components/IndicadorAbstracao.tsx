"use client";

import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { faixaDeAbstracao } from "@/components/abstracao-faixas";
import Peca from "@/components/Peca";

interface IndicadorAbstracaoProps {
  nota: number;
  explicacao: string;
}

/** Folga mínima entre o balão e a borda da tela. */
const MARGEM = 16;

/**
 * Nota de abstração (0 a 10) de um curso, com uma peça do logo e uma barra de
 * 10 segmentos. O gatilho é um botão; o balão com a explicação abre ao passar o
 * mouse, ao focar pelo teclado e ao tocar, e fecha com Esc ou ao tocar fora.
 * O balão fica sempre no DOM (`aria-describedby` lê o texto mesmo oculto) e, ao
 * abrir, é reposicionado antes da pintura para não sair da tela.
 */
export default function IndicadorAbstracao({
  nota,
  explicacao,
}: IndicadorAbstracaoProps) {
  const faixa = faixaDeAbstracao(nota);
  const idBalao = useId();
  const raiz = useRef<HTMLSpanElement>(null);
  const balao = useRef<HTMLSpanElement>(null);

  const [mouse, setMouse] = useState(false);
  const [foco, setFoco] = useState(false);
  const [fixo, setFixo] = useState(false);
  const [desloc, setDesloc] = useState(0);
  const aberto = mouse || foco || fixo;

  // Mantém o balão dentro da largura da tela (390 px incluído).
  useLayoutEffect(() => {
    if (!aberto || !balao.current) return;
    const rect = balao.current.getBoundingClientRect();
    const base = rect.left - desloc;
    const largura = document.documentElement.clientWidth;
    const maximo = Math.max(MARGEM, largura - MARGEM - rect.width);
    const alvo = Math.min(Math.max(base, MARGEM), maximo);
    const novo = Math.round(alvo - base);
    if (novo !== desloc) setDesloc(novo);
  }, [aberto, desloc]);

  // Esc fecha; toque ou clique fora fecha (no iOS o botão nem chega a ter foco).
  useEffect(() => {
    if (!aberto) return;
    const fechar = () => {
      setMouse(false);
      setFoco(false);
      setFixo(false);
    };
    const aoTeclar = (e: KeyboardEvent) => {
      if (e.key === "Escape") fechar();
    };
    const aoApontar = (e: PointerEvent) => {
      if (raiz.current && !raiz.current.contains(e.target as Node)) fechar();
    };
    document.addEventListener("keydown", aoTeclar);
    document.addEventListener("pointerdown", aoApontar);
    return () => {
      document.removeEventListener("keydown", aoTeclar);
      document.removeEventListener("pointerdown", aoApontar);
    };
  }, [aberto]);

  return (
    <span
      ref={raiz}
      className="relative inline-block max-w-full"
      onPointerEnter={(e) => {
        if (e.pointerType !== "touch") setMouse(true);
      }}
      onPointerLeave={() => setMouse(false)}
    >
      <button
        type="button"
        aria-describedby={idBalao}
        onClick={() => setFixo((v) => !v)}
        onFocus={(e) => {
          if (e.currentTarget.matches(":focus-visible")) setFoco(true);
        }}
        onBlur={() => {
          setFoco(false);
          setFixo(false);
        }}
        className="group/indicador inline-flex min-h-11 max-w-full cursor-help items-center gap-2.5 text-left text-base text-text"
      >
        <span className="sr-only">
          Abstração {nota} de 10, {faixa.rotulo}
        </span>
        <span aria-hidden="true">Abstração</span>
        <span
          aria-hidden="true"
          className="font-display font-semibold tabular-nums"
        >
          {nota}
          <span className="font-normal text-text/70">/10</span>
        </span>
        {/* Régua fina: a parte cheia tem a cor da faixa. */}
        <span
          aria-hidden="true"
          className="relative h-0.5 w-14 bg-secondary/20 transition-[height] group-hover/indicador:h-1"
        >
          <span
            className={`absolute inset-y-0 left-0 ${faixa.corBarra}`}
            style={{ width: `${nota * 10}%` }}
          />
        </span>
      </button>

      <span
        ref={balao}
        id={idBalao}
        role="tooltip"
        style={{ left: desloc, width: "min(21rem, calc(100vw - 2rem))" }}
        className={`absolute top-full z-30 pt-2 ${aberto ? "block" : "hidden"}`}
      >
        <span
          className="block bg-secondary p-4 text-white"
          style={{ borderTopRightRadius: "1.25rem" }}
        >
          <span className="flex items-center gap-2 font-display text-base font-semibold">
            <Peca forma="quarto" className="h-3.5 w-3.5 shrink-0 text-white" />
            {nota}/10, {faixa.rotulo.toLowerCase()}
          </span>
          <span className="mt-1.5 block text-base leading-relaxed">
            {explicacao}
          </span>
        </span>
      </span>
    </span>
  );
}
