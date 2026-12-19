import type { Metadata } from "next";
import Footer from "@/components/Footer";
import TasksWorkspace from "@/components/TasksWorkspace";

export const metadata: Metadata = {
  title: "Tarefas e Horas de Extensão — Projeto Axioma",
  description:
    "Quadro operacional de demandas da equipe e registro integrado de horas de extensão do Projeto Axioma.",
  robots: { index: false, follow: false },
};

export default function PainelTarefasPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <TasksWorkspace />
      </main>
      <Footer />
    </>
  );
}
