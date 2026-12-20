/**
 * Devolve a URL só se for absoluta e de esquema `http:` ou `https:`.
 *
 * Usada antes de qualquer `href` com URL vinda da API: `javascript:`, `data:`
 * e `blob:` não passam. Qualquer outro valor (vazio, relativo, malformado)
 * devolve `undefined`, e o componente deve então omitir o link.
 */
export function safeHttpUrl(
  value: string | null | undefined,
): string | undefined {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      return undefined;
    }
    return url.href;
  } catch {
    return undefined;
  }
}
