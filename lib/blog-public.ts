import { unstable_cache } from "next/cache";
import { cache } from "react";
import type { BlogPostCard, BlogPostPage } from "@/lib/blog";
import { getServerApiOrigin } from "@/lib/edition";

/**
 * Publicar, mudar ou tirar um texto do ar refaz as páginas na hora, a pedido do painel
 * (app/api/revalidate). O prazo de uma hora só conta se esse pedido falhar.
 */
const REVALIDATE_SECONDS = 3600;

/** Guarda a última resposta boa, como as edições: a API fora do ar não tira os textos do site. */
const fetchBlog = unstable_cache(
  async (apiOrigin: string, path: string): Promise<unknown> => {
    const response = await fetch(`${apiOrigin}/api/v1/blog${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8_000),
    });
    if (response.status === 404) return null;
    if (!response.ok) throw new Error(`Postulado: a API respondeu ${response.status}`);
    return response.json();
  },
  ["postulado"],
  { revalidate: REVALIDATE_SECONDS },
);

/**
 * Textos no ar, do mais novo ao mais antigo. O menu, o rodapé e a página perguntam a mesma
 * coisa: o `cache` do React faz uma consulta só por página.
 */
export const getPublishedPosts = cache(async (): Promise<BlogPostCard[]> => {
  const apiOrigin = getServerApiOrigin();
  if (!apiOrigin) return [];
  try {
    const posts = await fetchBlog(apiOrigin, "/posts");
    // Todas as páginas passam por aqui. Durante um deploy, o site novo pode falar com uma
    // API que ainda não tem o blog.
    return Array.isArray(posts) ? posts : [];
  } catch {
    return [];
  }
});

/** O blog aparece no menu e no rodapé? */
export async function hasPublishedPosts(): Promise<boolean> {
  return (await getPublishedPosts()).length > 0;
}

/** Um texto no ar, ou `null` se não existe ou saiu do ar. Se a API falha, o erro sobe. */
export const getPublishedPost = cache(
  async (slug: string): Promise<BlogPostPage | null> => {
    const apiOrigin = getServerApiOrigin();
    if (!apiOrigin) return null;
    const path = `/posts/${encodeURIComponent(slug)}`;
    return (await fetchBlog(apiOrigin, path)) as BlogPostPage | null;
  },
);
