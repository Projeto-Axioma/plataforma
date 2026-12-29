"use client";

import { useEffect, useState } from "react";
import type { StudentAttempt } from "@/lib/activities";
import { startStopwatch } from "@/lib/stopwatch";

const RETRY_SECONDS = 5;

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
    const elapsedSeconds = startStopwatch();
    let endedAt = -Infinity;
    const id = window.setInterval(() => {
      const elapsed = elapsedSeconds();
      setLeft(Math.max(0, Math.ceil(total - elapsed)));
      if (elapsed >= total && elapsed - endedAt >= RETRY_SECONDS) {
        endedAt = elapsed;
        onEnd();
      }
    }, 500);
    return () => window.clearInterval(id);
  }, [attempt, onEnd]);

  return left;
}
