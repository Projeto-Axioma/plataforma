import type { Metadata } from "next";
import { redirect } from "next/navigation";
import Footer from "@/components/Footer";
import ForumThreadWorkspace from "@/components/forum/ForumThreadWorkspace";
import { isUuid } from "@/lib/uuid";

export const metadata: Metadata = {
  title: "Dúvida — Projeto Axioma",
  description: "Pergunta do fórum da turma e as respostas dela.",
};

export default async function PainelDuvidaPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!isUuid(id)) redirect("/painel/duvidas");

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <ForumThreadWorkspace key={id} questionId={id} />
      </main>
      <Footer />
    </>
  );
}
