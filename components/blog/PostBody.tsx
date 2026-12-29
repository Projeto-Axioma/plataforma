import "katex/dist/katex.min.css";
import type { BlogImage } from "@/lib/blog";
import { renderPostBody } from "@/lib/post-body";

interface PostBodyProps {
  post: { body: string; images: BlogImage[] };
  imageUrl: (imageId: string) => string;
}

/** O texto formatado. As fórmulas já vão prontas no HTML da página. */
export default function PostBody({ post, imageUrl }: PostBodyProps) {
  return (
    <div className="texto-do-blog">{renderPostBody(post, imageUrl)}</div>
  );
}
