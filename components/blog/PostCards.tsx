import Link from "next/link";
import PostCover from "@/components/blog/PostCover";
import { BLOG_AREA_LABELS, type BlogPostCard } from "@/lib/blog";
import { longDateText } from "@/lib/date-time";

interface PostCardsProps {
  posts: BlogPostCard[];
  /** Nível do título de cada texto na página em que a lista está. */
  heading: "h2" | "h3";
}

/** Textos do blog lado a lado. */
export default function PostCards({ posts, heading: Heading }: PostCardsProps) {
  return (
    <ul className="grid gap-x-9 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
      {posts.map((post) => (
        <li key={post.slug} className="relative min-w-0">
          <PostCover
            slug={post.slug}
            area={post.area}
            className="aspect-[2/1] rounded-tr-[2.5rem]"
          />
          <p className="rotulo mt-4">{BLOG_AREA_LABELS[post.area]}</p>
          <Heading className="mt-1 font-display text-2xl font-semibold leading-tight">
            {/* O link cobre o cartão inteiro. */}
            <Link
              href={`/postulado/${post.slug}`}
              className="decoration-2 underline-offset-4 after:absolute after:inset-0 hover:underline"
            >
              {post.title}
            </Link>
          </Heading>
          <p className="mt-2 text-[1.0625rem] leading-normal">{post.summary}</p>
          <p className="mt-3 text-base text-secondary">
            {post.author_name}, {longDateText(post.published_at)}
          </p>
        </li>
      ))}
    </ul>
  );
}
