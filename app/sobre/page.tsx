import type { Metadata } from "next";
import About from "@/components/About";
import Footer from "@/components/Footer";
import Historia from "@/components/Historia";

export const metadata: Metadata = {
  title: "Sobre — Projeto Axioma",
  description:
    "O que é o Projeto Axioma, como o projeto de extensão do IMPA Tech nasceu, o que já fizemos e quem orienta e dá as aulas.",
};

export default function SobrePage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <About />
        <Historia />
      </main>
      <Footer />
    </>
  );
}
