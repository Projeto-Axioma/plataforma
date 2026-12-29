import FooterContent from "@/components/FooterContent";
import { hasPublishedPosts } from "@/lib/blog-public";

export default async function Footer() {
  return <FooterContent showBlog={await hasPublishedPosts()} />;
}
