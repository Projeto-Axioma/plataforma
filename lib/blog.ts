import {
  apiRequest,
  getApiBaseUrl,
  jsonBody,
  revalidatePublicPaths,
} from "./api.ts";

/** Postulado, o blog do Axioma (api/app/api/v1/blog.py). */

export type BlogArea = "matematica" | "computacao" | "dados" | "fisica";

export const BLOG_AREA_LABELS: Record<BlogArea, string> = {
  matematica: "Matemática",
  computacao: "Computação",
  dados: "Dados",
  fisica: "Física",
};

export type BlogPostStatus = "rascunho" | "em_revisao" | "publicado";

export interface BlogImage {
  id: string;
  width: number;
  height: number;
}

/** Texto publicado, como aparece na lista. */
export interface BlogPostCard {
  slug: string;
  title: string;
  summary: string;
  area: BlogArea;
  author_name: string;
  author_about: string;
  published_at: string;
  reading_minutes: number;
}

export interface BlogPostPage extends BlogPostCard {
  body: string;
  images: BlogImage[];
}

/** O que se escreve em um texto. */
export interface BlogPostContent {
  title: string;
  summary: string;
  body: string;
  area: BlogArea;
  author_name: string;
  author_about: string;
}

export interface EditorPostItem {
  id: string;
  title: string;
  area: BlogArea;
  author_name: string;
  status: BlogPostStatus;
  /** O que mudar, dito pelo ADM que devolveu o texto. */
  review_note: string | null;
  created_by_id: string | null;
  updated_at: string;
  published_at: string | null;
}

export interface EditorPost extends EditorPostItem, BlogPostContent {
  slug: string;
  /** Muda a cada gravação: a API recusa quem ainda está com a anterior. */
  version: number;
  images: BlogImage[];
}

const EDITOR = "/api/v1/blog/editor";

export function listEditorPosts(): Promise<EditorPostItem[]> {
  return apiRequest(`${EDITOR}/posts`);
}

export function createBlogPost(title: string): Promise<EditorPost> {
  return apiRequest(`${EDITOR}/posts`, jsonBody("POST", { title }));
}

export function readEditorPost(postId: string): Promise<EditorPost> {
  return apiRequest(`${EDITOR}/posts/${postId}`);
}

export function saveBlogPost(
  { id, version }: EditorPost,
  content: BlogPostContent,
): Promise<EditorPost> {
  return apiRequest(
    `${EDITOR}/posts/${id}`,
    jsonBody("PUT", { version, ...content }),
  );
}

export function changeBlogPostStatus(
  { id, version }: EditorPost,
  status: BlogPostStatus,
  reviewNote: string | null = null,
): Promise<EditorPost> {
  return apiRequest(
    `${EDITOR}/posts/${id}/status`,
    jsonBody("PUT", { version, status, review_note: reviewNote }),
  );
}

/**
 * Refaz no site a lista do blog, a página de um texto e as imagens dele. As páginas dos outros
 * textos se atualizam sozinhas em até uma hora: guardadas, elas abrem mesmo com a API dormindo.
 */
export async function refreshPublicPost(
  { slug, images }: EditorPost,
  change: "mudou" | "entrou" | "saiu",
): Promise<void> {
  if (change !== "mudou") {
    // O primeiro texto que entra e o último que sai mudam o menu de todas as páginas.
    const posts = await listEditorPosts();
    const live = posts.filter(({ status }) => status === "publicado").length;
    if (live === (change === "entrou" ? 1 : 0)) {
      return revalidatePublicPaths(["/*"]);
    }
  }
  return revalidatePublicPaths([
    "/postulado",
    `/postulado/${slug}`,
    ...images.map(({ id }) => publicImageUrl(id)),
  ]);
}

export function deleteBlogPost(postId: string): Promise<void> {
  return apiRequest(`${EDITOR}/posts/${postId}`, { method: "DELETE" });
}

export function uploadBlogImage(postId: string, file: File): Promise<BlogImage> {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest(`${EDITOR}/posts/${postId}/images`, {
    method: "POST",
    body: formData,
  });
}

/** Imagem de um rascunho, que só a equipe vê. */
export function draftImageUrl(imageId: string): string {
  return `${getApiBaseUrl()}${EDITOR}/images/${imageId}`;
}

/** Imagem de um texto publicado (app/postulado/imagens). */
export function publicImageUrl(imageId: string): `/postulado/${string}` {
  return `/postulado/imagens/${imageId}`;
}
