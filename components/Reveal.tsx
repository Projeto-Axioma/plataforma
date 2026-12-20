"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

interface RevealProps {
  children: ReactNode;
  className?: string;
}

/*
 * Entrada suave de um bloco ao rolar a página, sem biblioteca de animação.
 * O conteúdo nasce visível (servidor, buscadores e quem está sem JavaScript
 * veem tudo). Depois de montar, só os blocos que ainda estão fora da tela
 * ficam "armados" e sobem 20 px com fade quando entram na tela, uma vez.
 * A animação fica no CSS (`.revela` em app/globals.css), que respeita
 * prefers-reduced-motion.
 */
export function Reveal({ children, className = "" }: RevealProps) {
  const ref = useRef<HTMLDivElement>(null);
  const [estado, setEstado] = useState<"visivel" | "armado" | "revelado">("visivel");

  useEffect(() => {
    const bloco = ref.current;
    if (!bloco || typeof IntersectionObserver === "undefined") return;
    if (bloco.getBoundingClientRect().top < window.innerHeight) return;
    setEstado("armado");
    const observador = new IntersectionObserver(
      (entradas) => {
        if (entradas.some((entrada) => entrada.isIntersecting)) {
          setEstado("revelado");
          observador.disconnect();
        }
      },
      { rootMargin: "0px 0px -60px 0px" },
    );
    observador.observe(bloco);
    return () => observador.disconnect();
  }, []);

  return (
    <div ref={ref} data-revela={estado} className={`revela ${className}`}>
      {children}
    </div>
  );
}

export default Reveal;
