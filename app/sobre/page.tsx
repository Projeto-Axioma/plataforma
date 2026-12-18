import type { Metadata } from "next";
import About from "@/components/About";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Sobre — Projeto Axioma",
  description:
    "O que é o Projeto Axioma, quem dá as aulas e quem orienta o projeto de extensão do IMPA Tech.",
};

export default function SobrePage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <About />
      </main>
      <Footer />
    </>
  );
}
