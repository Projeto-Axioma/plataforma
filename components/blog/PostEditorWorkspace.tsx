"use client";

import { useCallback } from "react";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import PostEditor from "@/components/blog/PostEditor";
import { ParteCarregando } from "@/components/painel/PainelUI";
import { readEditorPost } from "@/lib/blog";
import { useLoaded } from "@/lib/use-loaded";

/** Um texto do blog, para a equipe escrever, revisar e publicar. */
export default function PostEditorWorkspace({ postId }: { postId: string }) {
  const {
    data: post,
    setData: setPost,
    errorMessage,
    reload,
  } = useLoaded(useCallback(() => readEditorPost(postId), [postId]));

  return (
    <PortalSectionFrame
      allowedRoles={["ADM", "MEMBRO"]}
      friso={2}
      title={post?.title ?? "Texto do blog"}
      subtitle="Postulado, o blog do Axioma"
      parent={{ href: "/painel/postulado", texto: "Todos os textos" }}
    >
      {(user) =>
        post ? (
          <PostEditor post={post} onPost={setPost} user={user} />
        ) : (
          <ParteCarregando erro={errorMessage} aoTentar={reload} />
        )
      }
    </PortalSectionFrame>
  );
}
