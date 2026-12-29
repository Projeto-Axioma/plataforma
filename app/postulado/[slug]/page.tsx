import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Footer from "@/components/Footer";
import PostArticle from "@/components/blog/PostArticle";
import PostCards from "@/components/blog/PostCards";
import WriteToBlog from "@/components/blog/WriteToBlog";
import { publicImageUrl } from "@/lib/blog";
import { getPublishedPost, getPublishedPosts } from "@/lib/blog-public";

interface PostPageProps {
  params: Promise<{ slug: string }>;
}

const OTHER_POSTS = 3;

/**
 * Nenhum texto é gerado no build, que não pode depender de a API responder. Cada um é gerado
 * na primeira visita e fica guardado.
 */
export function generateStaticParams() {
  return [];
}

export async function generateMetadata({
  params,
}: PostPageProps): Promise<Metadata> {
  const post = await getPublishedPost((await params).slug);
  if (!post) return { title: "Texto não encontrado — Postulado" };
  const title = `${post.title} — Postulado`;
  return {
    title,
    description: post.summary,
    authors: [{ name: post.author_name }],
    openGraph: {
      title,
      description: post.summary,
      type: "article",
      locale: "pt_BR",
      siteName: "Projeto Axioma — IMPA Tech",
      publishedTime: post.published_at,
      authors: [post.author_name],
    },
  };
}

export default async function PostPage({ params }: PostPageProps) {
  const { slug } = await params;
  const post = await getPublishedPost(slug);
  if (!post) notFound();
  const others = (await getPublishedPosts())
    .filter((other) => other.slug !== slug)
    .slice(0, OTHER_POSTS);

  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-surface px-4 pb-16 pt-8 text-text sm:px-6 lg:px-12 lg:pb-24 lg:pt-10"
      >
        <div className="mx-auto max-w-pagina">
          <p className="mb-8 lg:mb-10">
            <Link href="/postulado" className="link-texto">
              Todos os textos do Postulado
            </Link>
          </p>
          <PostArticle post={post} imageUrl={publicImageUrl} />
          <WriteToBlog />
          {others.length > 0 && (
            <section aria-labelledby="titulo-outros" className="mt-16">
              <h2
                id="titulo-outros"
                className="mb-8 font-display text-3xl font-semibold tracking-tight sm:text-4xl"
              >
                Outros textos
              </h2>
              <PostCards posts={others} heading="h3" />
            </section>
          )}
        </div>
      </main>
      <Footer />
    </>
  );
}
