import type { Metadata } from "next";
import Footer from "@/components/Footer";
import GradesWorkspace from "@/components/academic/GradesWorkspace";

export const metadata: Metadata = {
  title: "Notas e Google Sheets — Projeto Axioma",
  description:
    "Lançamento de avaliações por questão, boletim do aluno e sincronização com Google Sheets.",
};

export default function PainelNotasPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <GradesWorkspace />
      </main>
      <Footer />
    </>
  );
}
