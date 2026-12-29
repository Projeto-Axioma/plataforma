import type { Metadata } from "next";
import { redirect } from "next/navigation";
import Footer from "@/components/Footer";
import PostEditorWorkspace from "@/components/blog/PostEditorWorkspace";
import { isUuid } from "@/lib/uuid";

export const metadata: Metadata = {
  title: "Texto do blog — Projeto Axioma",
  description: "Escrita, revisão e publicação de um texto do Postulado.",
};

export default async function PainelTextoPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!isUuid(id)) redirect("/painel/postulado");

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <PostEditorWorkspace key={id} postId={id} />
      </main>
      <Footer />
    </>
  );
}
