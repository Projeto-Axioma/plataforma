import PostBody from "@/components/blog/PostBody";
import PostCover from "@/components/blog/PostCover";
import {
  BLOG_AREA_LABELS,
  type BlogImage,
  type BlogPostContent,
} from "@/lib/blog";
import { longDateText } from "@/lib/date-time";
import { countText } from "@/lib/text";

interface PostArticleProps {
  post: BlogPostContent & {
    slug: string;
    images: BlogImage[];
    /** Só depois de publicado. */
    published_at?: string | null;
    reading_minutes?: number;
  };
  imageUrl: (imageId: string) => string;
}

/** Um texto por inteiro. É o mesmo na página do blog e na prévia de quem escreve. */
export default function PostArticle({ post, imageUrl }: PostArticleProps) {
  return (
    <article className="@container">
      <header className="grid gap-8 @3xl:grid-cols-[7fr_5fr] @3xl:gap-12">
        <div className="min-w-0 self-center">
          <p className="rotulo">{BLOG_AREA_LABELS[post.area]}</p>
          <h1 className="mt-2 font-display text-4xl font-semibold leading-[1.06] tracking-tight @xl:text-5xl @5xl:text-6xl">
            {post.title}
          </h1>
          {post.summary && (
            <p className="mt-5 text-lg leading-relaxed @xl:text-xl">
              {post.summary}
            </p>
          )}
          <div className="mt-6 text-base leading-relaxed">
            <p>
              Por <strong className="font-semibold">{post.author_name}</strong>
              {post.author_about && `, ${post.author_about}`}
            </p>
            {post.published_at && (
              <p className="text-secondary">
                <time dateTime={post.published_at}>
                  {longDateText(post.published_at)}
                </time>
                , {countText(post.reading_minutes, "minuto", "minutos")} de
                leitura
              </p>
            )}
          </div>
        </div>
        <PostCover
          slug={post.slug}
          area={post.area}
          className="aspect-[2/1] rounded-tr-[3.5rem] @3xl:aspect-[4/3]"
        />
      </header>
      <div className="mt-10 @3xl:mt-14">
        <PostBody post={post} imageUrl={imageUrl} />
      </div>
    </article>
  );
}
