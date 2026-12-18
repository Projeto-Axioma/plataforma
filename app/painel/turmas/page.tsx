import type { Metadata } from "next";
import Footer from "@/components/Footer";
import CoursesWorkspace from "@/components/academic/CoursesWorkspace";

export const metadata: Metadata = {
  title: "Turmas — Projeto Axioma",
  description:
    "Gestão de turmas ativas, alunos matriculados, frequência e integração com Google Sheets.",
};

export default function PainelTurmasPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <CoursesWorkspace />
      </main>
      <Footer />
    </>
  );
}
