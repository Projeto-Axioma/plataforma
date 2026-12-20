"use client";

import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import Peca from "@/components/Peca";

interface Slide {
  titulo: string;
  conteudo: ReactNode;
}

function Seta({ voltar = false }: { voltar?: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      className={`size-5 ${voltar ? "rotate-180" : ""}`}
    >
      <path d="M9 18l6-6-6-6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function Carousel({ slides }: { slides: Slide[] }) {
  const secao = useRef<HTMLElement>(null);
  const [ativo, definirAtivo] = useState(0);
  const [anuncio, anunciar] = useState("");
  const [pausado, pausar] = useState(false);
  const [sobPonteiro, marcarPonteiro] = useState(false);
  const [comFoco, marcarFoco] = useState(false);
  const total = slides.length;
  const emPausa = pausado || sobPonteiro || comFoco;

  useEffect(() => {
    const elemento = secao.current;
    if (!elemento || emPausa) return;

    const reduzir = window.matchMedia("(prefers-reduced-motion: reduce)");
    let naTela = typeof IntersectionObserver === "undefined";
    let intervalo: number | undefined;

    // Só conta os 6,5 s com o carrossel e a aba visíveis. Mudanças automáticas
    // não ocupam a região de anúncios do leitor de tela.
    function atualizar() {
      window.clearInterval(intervalo);
      if (!naTela || document.hidden || reduzir.matches) return;
      intervalo = window.setInterval(() => {
        definirAtivo((anterior) => (anterior + 1) % total);
        anunciar("");
      }, 6500);
    }

    const observador = naTela
      ? null
      : new IntersectionObserver(([entrada]) => {
          naTela = entrada.isIntersecting;
          atualizar();
        });
    observador?.observe(elemento);
    reduzir.addEventListener("change", atualizar);
    document.addEventListener("visibilitychange", atualizar);
    atualizar();

    return () => {
      window.clearInterval(intervalo);
      observador?.disconnect();
      reduzir.removeEventListener("change", atualizar);
      document.removeEventListener("visibilitychange", atualizar);
    };
  }, [emPausa, total]);

  function irPara(indice: number) {
    const destino = (indice + total) % total;
    definirAtivo(destino);
    anunciar(`${destino + 1} de ${total}. ${slides[destino].titulo}`);
  }

  function navegar(evento: KeyboardEvent<HTMLElement>) {
    if (evento.altKey || evento.ctrlKey || evento.metaKey || evento.shiftKey)
      return;
    if (evento.key !== "ArrowLeft" && evento.key !== "ArrowRight") return;
    evento.preventDefault();
    // O link do slide atual vai sair da ordem de tabulação.
    if (evento.target instanceof Element && evento.target.closest(".slide")) {
      evento.currentTarget.focus({ preventScroll: true });
    }
    irPara(ativo + (evento.key === "ArrowLeft" ? -1 : 1));
  }

  return (
    <section
      id="destaques"
      ref={secao}
      aria-roledescription="carrossel"
      aria-labelledby="titulo-destaques"
      tabIndex={0}
      onKeyDown={navegar}
      onPointerEnter={(evento) =>
        marcarPonteiro(evento.pointerType === "mouse")
      }
      onPointerLeave={() => marcarPonteiro(false)}
      onFocus={() => marcarFoco(true)}
      onBlur={(evento) => {
        if (!evento.currentTarget.contains(evento.relatedTarget))
          marcarFoco(false);
      }}
      className="bg-background px-4 py-10 sm:px-6 lg:px-12 lg:py-14"
    >
      <div className="mx-auto max-w-pagina">
        <div className="flex flex-wrap items-center justify-between gap-5">
          <h2
            id="titulo-destaques"
            className="font-display text-4xl font-semibold tracking-tight sm:text-5xl"
          >
            O Axioma por dentro
          </h2>
          <div className="controles-slides flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => pausar(!pausado)}
              className="link-texto min-h-11 min-w-18 text-left motion-reduce:hidden"
            >
              {pausado ? "Retomar" : "Pausar"}
              <span className="sr-only"> troca automática de slides</span>
            </button>
            <button
              type="button"
              onClick={() => irPara(ativo - 1)}
              aria-label="Slide anterior"
              className="botao botao-contorno botao-pequeno w-11 px-0"
            >
              <Seta voltar />
            </button>
            <span className="font-display text-lg font-medium tabular-nums">
              {ativo + 1} de {total}
            </span>
            <button
              type="button"
              onClick={() => irPara(ativo + 1)}
              aria-label="Próximo slide"
              className="botao botao-contorno botao-pequeno w-11 px-0"
            >
              <Seta />
            </button>
            <span className="sr-only" role="status">
              {anuncio}
            </span>
          </div>
        </div>

        <div className="mt-6 grid gap-10 lg:mt-9">
          {slides.map(({ titulo, conteudo }, indice) => (
            <div
              key={titulo}
              className="slide self-center"
              role="group"
              aria-roledescription="slide"
              aria-label={`${indice + 1} de ${total}`}
              data-ativo={indice === ativo ? "" : undefined}
            >
              {conteudo}
            </div>
          ))}
        </div>

        <div
          role="group"
          aria-label="Selecionar slide em destaque"
          className="controles-slides mt-6 flex flex-wrap justify-center gap-2 lg:mt-8"
        >
          {slides.map(({ titulo }, indice) => (
            <button
              key={titulo}
              type="button"
              onClick={() => irPara(indice)}
              aria-label={`Ir para slide ${indice + 1}: ${titulo}`}
              aria-current={indice === ativo ? "true" : undefined}
              className="group relative h-12 w-11"
            >
              <Peca
                forma="arco"
                className={`absolute inset-0 size-full transition-colors ${
                  indice === ativo
                    ? "text-secondary"
                    : "text-alternative group-hover:text-primary"
                }`}
              />
              <span
                className={`relative top-1 font-display text-xl font-semibold ${indice === ativo ? "text-white" : "text-text"}`}
              >
                {indice + 1}
              </span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
