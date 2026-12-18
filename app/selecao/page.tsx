import type { Metadata } from "next";
import Footer from "@/components/Footer";
import Selection from "@/components/Selection";

export const metadata: Metadata = {
  title: "Seleção — Projeto Axioma",
  description:
    "Etapas do processo seletivo do Projeto Axioma: inscrição, prova, convocação e início das aulas.",
};

export default function SelecaoPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <Selection />
      </main>
      <Footer />
    </>
  );
}
