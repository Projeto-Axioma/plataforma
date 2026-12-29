"use client";

import { useEffect } from "react";

const BUSY_EVERY_MS = 5_000;
const CALM_EVERY_MS = 60_000;
const CALM_AFTER_MS = 10 * 60_000;

/**
 * Chama `refresh` de tempos em tempos, enquanto `active` e com a página à vista: a cada 5
 * segundos ou, depois de 10 minutos sem novidade, a cada minuto.
 *
 * `refresh` diz se trouxe novidade, trata os próprios erros e precisa vir de um `useCallback`.
 */
export function useLive(refresh: () => Promise<boolean>, active: boolean) {
  useEffect(() => {
    if (!active) return;
    let busyUntil = Date.now() + CALM_AFTER_MS;
    let refreshing = false;
    let stopped = false;
    let timer = 0;

    function schedule() {
      timer = window.setTimeout(
        turn,
        Date.now() < busyUntil ? BUSY_EVERY_MS : CALM_EVERY_MS,
      );
    }

    async function turn() {
      if (document.hidden) return schedule();
      refreshing = true;
      const news = await refresh();
      refreshing = false;
      if (stopped) return;
      if (news) busyUntil = Date.now() + CALM_AFTER_MS;
      schedule();
    }

    // Quem volta para a página vê logo como ela está.
    function handleVisibility() {
      if (document.hidden || refreshing) return;
      window.clearTimeout(timer);
      turn();
    }

    schedule();
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [refresh, active]);
}
