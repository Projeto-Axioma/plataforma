import type { Metadata } from "next";
import { Suspense } from "react";
import Footer from "@/components/Footer";
import ForumWorkspace from "@/components/forum/ForumWorkspace";
import { PainelCarregando } from "@/components/painel/PainelUI";

export const metadata: Metadata = {
  title: "Dúvidas da turma — Projeto Axioma",
  description:
    "Fórum de cada turma: alunos perguntam, colegas e equipe respondem.",
};

export default function PainelDuvidasPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <Suspense fallback={<PainelCarregando texto="Carregando o fórum..." />}>
          <ForumWorkspace />
        </Suspense>
      </main>
      <Footer />
    </>
  );
}
