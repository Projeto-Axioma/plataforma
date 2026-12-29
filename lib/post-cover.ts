export const COVER_COLUMNS = 4;
export const COVER_ROWS = 3;

/** Giros possíveis de uma peça, no sentido horário. */
export type QuarterTurn = 0 | 90 | 180 | 270;

/**
 * Giro de cada quarto de círculo da capa, da esquerda para a direita e de cima para baixo.
 *
 * Sai do endereço do texto: cada texto tem a sua capa, e ela é sempre a mesma. São dois bits
 * por peça, tirados de um hash de 32 bits do endereço (FNV-1a, com a mistura final do Murmur3).
 */
export function coverTurns(slug: string): QuarterTurn[] {
  let hash = 0x811c9dc5;
  for (const char of slug) {
    hash = Math.imul(hash ^ char.codePointAt(0), 0x01000193);
  }
  hash = Math.imul(hash ^ (hash >>> 16), 0x85ebca6b);
  hash = Math.imul(hash ^ (hash >>> 13), 0xc2b2ae35);
  hash ^= hash >>> 16;
  return Array.from(
    { length: COVER_COLUMNS * COVER_ROWS },
    (_, index) => (((hash >>> (2 * index)) & 3) * 90) as QuarterTurn,
  );
}
