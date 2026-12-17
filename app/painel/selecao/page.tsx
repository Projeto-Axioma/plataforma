import type { Metadata } from "next";
import Footer from "@/components/Footer";
import SelectionWorkspace from "@/components/SelectionWorkspace";

export const metadata: Metadata = {
  title: "Processo Seletivo e Provas — Projeto Axioma",
  description:
    "Inscrição na Chamada 2027.1, fluxo de reingresso e prova objetiva on-line do Projeto Axioma.",
};

export default function PainelSelecaoPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <SelectionWorkspace />
      </main>
      <Footer />
    </>
  );
}
