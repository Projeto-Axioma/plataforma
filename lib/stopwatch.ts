/**
 * Começa a contar agora. A função devolvida diz quantos segundos se passaram.
 *
 * O relógio de `performance.now()` pode parar enquanto o aparelho dorme, e o do sistema muda
 * se alguém o acertar: vale o que andou mais.
 */
export function startStopwatch(): () => number {
  const wallStart = Date.now();
  const steadyStart = performance.now();
  return () =>
    Math.max(
      0,
      Date.now() - wallStart,
      performance.now() - steadyStart,
    ) / 1000;
}
