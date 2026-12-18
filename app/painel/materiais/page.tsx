import type { Metadata } from "next";
import Footer from "@/components/Footer";
import MaterialsWorkspace from "@/components/academic/MaterialsWorkspace";

export const metadata: Metadata = {
  title: "Materiais das Turmas — Projeto Axioma",
  description:
    "Notas de aula, listas de exercícios e gabaritos liberados da turma no Projeto Axioma.",
};

export default function PainelMateriaisPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <MaterialsWorkspace />
      </main>
      <Footer />
    </>
  );
}
