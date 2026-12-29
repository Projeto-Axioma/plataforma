import type { BlogPostContent } from "./blog.ts";

/**
 * O que a pessoa escreveu e ainda não salvou, guardado neste navegador. Fechar a aba, trocar
 * de página ou ficar sem login não leva o texto embora.
 */
export interface DraftCopy {
  /** Versão do texto em que ela começou a escrever. */
  version: number;
  content: BlogPostContent;
}

const storageKey = (postId: string) => `axioma:postulado:${postId}`;

export function writeDraftCopy(postId: string, copy: DraftCopy | null): void {
  try {
    if (copy) localStorage.setItem(storageKey(postId), JSON.stringify(copy));
    else localStorage.removeItem(storageKey(postId));
  } catch {
    // O navegador pode recusar o armazenamento: aí vale só o que está na tela.
  }
}

export function readDraftCopy(postId: string): DraftCopy | null {
  try {
    return JSON.parse(localStorage.getItem(storageKey(postId)));
  } catch {
    return null;
  }
}
