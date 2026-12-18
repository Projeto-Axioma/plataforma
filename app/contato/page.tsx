import type { Metadata } from "next";
import Contact from "@/components/Contact";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Contato — Projeto Axioma",
  description:
    "E-mail da coordenação de extensão e endereço do IMPA Tech, onde acontecem as aulas do Projeto Axioma.",
};

export default function ContatoPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <Contact />
      </main>
      <Footer />
    </>
  );
}
