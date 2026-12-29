"use client";

import "katex/dist/katex.min.css";
import { useLayoutEffect, useRef, useSyncExternalStore } from "react";
import { hasMath, splitMath, type MathPart } from "@/lib/math-text";

type Katex = typeof import("katex").default;

/*
 * A biblioteca de fórmulas só é baixada quando a página tem uma fórmula, e uma vez só para
 * todos os textos.
 */
let katex: Katex | null = null;
const waiting = new Set<() => void>();

function subscribe(onLoad: () => void): () => void {
  waiting.add(onLoad);
  if (waiting.size === 1 && !katex) {
    import("katex")
      .then((library) => {
        katex = library.default;
        waiting.forEach((notify) => notify());
      })
      // Sem a biblioteca, a fórmula continua como foi escrita.
      .catch(() => undefined);
  }
  return () => waiting.delete(onLoad);
}

const currentKatex = () => katex;
const katexOnServer = () => null;

function Formula({ text, math }: MathPart) {
  const ref = useRef<HTMLSpanElement>(null);
  const library = useSyncExternalStore(subscribe, currentKatex, katexOnServer);

  useLayoutEffect(() => {
    if (!library || !ref.current) return;
    // Fórmula com erro aparece como foi escrita, em vermelho.
    library.render(text, ref.current, {
      displayMode: math === "block",
      throwOnError: false,
      errorColor: "var(--color-fisica)",
      strict: false,
    });
  }, [library, text, math]);

  // O KaTeX escreve dentro deste elemento; até ele chegar, fica a fórmula como foi escrita.
  return (
    <span key={library ? "pronta" : "crua"} ref={ref}>
      {library ? null : text}
    </span>
  );
}

/** Texto escrito por alunos e professores, com quebras de linha e fórmulas entre cifrões. */
export default function MathText({ children }: { children: string }) {
  if (!hasMath(children)) return children;
  return splitMath(children).map((part, index) =>
    part.math ? <Formula key={index} {...part} /> : part.text,
  );
}
