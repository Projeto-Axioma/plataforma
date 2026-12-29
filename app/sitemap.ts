import type { MetadataRoute } from "next";
import { getPublishedPosts } from "@/lib/blog-public";
import { SITE_URL } from "@/lib/site";

const PAGINAS: Array<{
  caminho: string;
  prioridade: number;
  frequencia: "weekly" | "monthly";
}> = [
  { caminho: "", prioridade: 1, frequencia: "weekly" },
  { caminho: "/selecao", prioridade: 0.9, frequencia: "weekly" },
  { caminho: "/catalogo", prioridade: 0.8, frequencia: "monthly" },
  { caminho: "/sobre", prioridade: 0.7, frequencia: "monthly" },
  { caminho: "/equipe", prioridade: 0.5, frequencia: "monthly" },
  { caminho: "/contato", prioridade: 0.5, frequencia: "monthly" },
  { caminho: "/privacidade", prioridade: 0.3, frequencia: "monthly" },
  { caminho: "/llms.txt", prioridade: 0.3, frequencia: "monthly" },
];

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const agora = new Date();
  const paginas = PAGINAS.map(({ caminho, prioridade, frequencia }) => ({
    url: `${SITE_URL}${caminho}`,
    lastModified: agora,
    changeFrequency: frequencia,
    priority: prioridade,
  }));
  const textos = await getPublishedPosts();
  if (textos.length === 0) return paginas;
  return [
    ...paginas,
    {
      url: `${SITE_URL}/postulado`,
      lastModified: textos[0].published_at,
      changeFrequency: "weekly",
      priority: 0.7,
    },
    ...textos.map(({ slug, published_at }) => ({
      url: `${SITE_URL}/postulado/${slug}`,
      lastModified: published_at,
    })),
  ];
}
