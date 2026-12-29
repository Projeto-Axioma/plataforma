"use client";

import { useEffect, useState } from "react";
import {
  createAnswerSaver,
  type AnswerSaverOptions,
  type PendingAnswers,
} from "@/lib/answer-saver";

/**
 * Fila das respostas que faltam salvar em uma prova ou atividade aberta na tela.
 *
 * As funções recebidas são as da primeira renderização: só podem usar o que não muda.
 */
export function useAnswerSaver(options: Omit<AnswerSaverOptions, "onChange">) {
  const [pending, setPending] = useState<PendingAnswers>(new Map());
  const [saver] = useState(() =>
    createAnswerSaver({ ...options, onChange: setPending }),
  );

  // Ao trocar de aba ou de aplicativo, ou quando a conexão volta, salva logo o que falta.
  useEffect(() => {
    function saveNow() {
      saver.flush();
    }
    document.addEventListener("visibilitychange", saveNow);
    window.addEventListener("online", saveNow);
    return () => {
      document.removeEventListener("visibilitychange", saveNow);
      window.removeEventListener("online", saveNow);
      saver.flush();
    };
  }, [saver]);

  const isSaved = pending.size === 0;
  useEffect(() => {
    if (isSaved) return;
    // O navegador pergunta antes de fechar a página com resposta por salvar.
    const askBeforeLeaving = (event: BeforeUnloadEvent) =>
      event.preventDefault();
    window.addEventListener("beforeunload", askBeforeLeaving);
    return () => window.removeEventListener("beforeunload", askBeforeLeaving);
  }, [isSaved]);

  return { pending, saver };
}
