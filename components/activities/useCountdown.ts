"use client";

import { useEffect, useState } from "react";
import type { StudentAttempt } from "@/lib/activities";

const RETRY_MS = 5000;

/**
 * Segundos que faltam para a tentativa acabar; nulo se ela não tem limite de tempo.
 *
 * Parte do que o servidor informou. `onEnd` é chamada no zero, e de novo a cada poucos
 * segundos enquanto a tentativa continuar aberta.
 */
export function useCountdown(
  attempt: StudentAttempt,
  onEnd: () => void,
): number | null {
  const [left, setLeft] = useState(attempt.remaining_seconds);

  useEffect(() => {
    const total = attempt.remaining_seconds;
    if (total === null) return;
    const wallStart = Date.now();
    const steadyStart = performance.now();
    let endedAt = -Infinity;
    const id = window.setInterval(() => {
      // Um relógio para quando o aparelho dorme, e o outro muda se alguém o acertar: vale o
      // que andou mais.
      const elapsed = Math.max(
        Date.now() - wallStart,
        performance.now() - steadyStart,
      );
      setLeft(Math.max(0, Math.ceil(total - elapsed / 1000)));
      if (elapsed >= total * 1000 && elapsed - endedAt >= RETRY_MS) {
        endedAt = elapsed;
        onEnd();
      }
    }, 500);
    return () => window.clearInterval(id);
  }, [attempt, onEnd]);

  return left;
}
