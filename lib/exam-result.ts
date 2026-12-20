import type { ExamAttemptStateResponse } from "./api";

/**
 * Nota que a tela da prova pode mostrar, ou `null` enquanto o resultado não foi publicado.
 *
 * Antes da publicação a API manda `score: null`; mostrar `score ?? 0` exibia "0.0" para
 * quem tinha acabado de enviar a prova.
 */
export function visibleExamScore(
  state: ExamAttemptStateResponse | null,
): number | null {
  const score = state?.attempt?.score ?? null;
  if (state?.results_published !== true || score === null) return null;
  return score;
}

/** A tentativa saiu de "em andamento" (enviada pelo candidato ou encerrada pelo servidor). */
export function attemptIsFinished(state: ExamAttemptStateResponse): boolean {
  return state.attempt !== null && state.attempt.status !== "em_andamento";
}
