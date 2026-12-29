import type { Metadata } from "next";
import Link from "next/link";
import Footer from "@/components/Footer";
import PostCards from "@/components/blog/PostCards";
import PostCover from "@/components/blog/PostCover";
import PostuladoMark from "@/components/blog/PostuladoMark";
import WriteToBlog from "@/components/blog/WriteToBlog";
import { BLOG_AREA_LABELS, type BlogPostCard } from "@/lib/blog";
import { getPublishedPosts } from "@/lib/blog-public";
import { longDateText } from "@/lib/date-time";
import { countText } from "@/lib/text";

export async function generateMetadata(): Promise<Metadata> {
  const posts = await getPublishedPosts();
  return {
    title: "Postulado, o blog do Projeto Axioma",
    description:
      "Textos curtos sobre matemática, computação, dados e física, escritos por quem estuda e pesquisa.",
    // Sem nenhum texto, a página não tem o que mostrar a quem vem de uma busca.
    robots: posts.length === 0 ? { index: false } : undefined,
  };
}

export default async function PostuladoPage() {
  const [newest, ...others] = await getPublishedPosts();
  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-surface px-4 pb-16 pt-9 text-text sm:px-6 lg:px-12 lg:pb-24 lg:pt-14"
      >
        <div className="mx-auto max-w-pagina">
          <h1 className="font-display text-[3.6rem] font-semibold sm:text-[5.4rem]">
            <PostuladoMark />
          </h1>
          <p className="mt-5 max-w-[44rem] text-lg leading-relaxed sm:text-xl sm:leading-relaxed">
            <strong className="font-semibold">
              O blog do Projeto Axioma.
            </strong>{" "}
            Textos curtos sobre matemática, computação, dados e física, escritos
            por quem estuda e pesquisa.
          </p>

          {newest ? (
            <NewestPost post={newest} />
          ) : (
            <p className="mt-12 border-t-2 border-secondary pt-6 text-lg">
              Ainda não há textos publicados.
            </p>
          )}
          {others.length > 0 && (
            <div className="mt-16">
              <PostCards posts={others} heading="h2" />
            </div>
          )}
          <WriteToBlog />
        </div>
      </main>
      <Footer />
    </>
  );
}

function NewestPost({ post }: { post: BlogPostCard }) {
  return (
    <article className="relative mt-12 grid gap-6 border-t-2 border-secondary pt-8 md:grid-cols-2 md:gap-12 lg:mt-14 lg:pt-10">
      <PostCover
        slug={post.slug}
        area={post.area}
        className="aspect-[2/1] rounded-tr-[3.5rem] md:aspect-[4/3]"
      />
      <div className="min-w-0 self-center">
        <p className="rotulo">{BLOG_AREA_LABELS[post.area]}</p>
        <h2 className="mt-2 font-display text-4xl font-semibold leading-[1.06] tracking-tight lg:text-5xl">
          <Link
            href={`/postulado/${post.slug}`}
            className="decoration-[3px] underline-offset-[0.18em] after:absolute after:inset-0 hover:underline"
          >
            {post.title}
          </Link>
        </h2>
        <p className="mt-4 text-lg leading-relaxed">{post.summary}</p>
        <p className="mt-5 text-base text-secondary">
          {post.author_name}, {longDateText(post.published_at)},{" "}
          {countText(post.reading_minutes, "minuto", "minutos")} de leitura
        </p>
      </div>
    </article>
  );
}
