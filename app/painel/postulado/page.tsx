import type { Metadata } from "next";
import Footer from "@/components/Footer";
import BlogWorkspace from "@/components/blog/BlogWorkspace";

export const metadata: Metadata = {
  title: "Postulado — Projeto Axioma",
  description: "Textos do blog do Axioma: rascunhos, revisão e publicação.",
};

export default function PainelPostuladoPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <BlogWorkspace />
      </main>
      <Footer />
    </>
  );
}
