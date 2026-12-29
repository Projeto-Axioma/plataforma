import type { Metadata } from "next";
import StudentAttendanceWorkspace from "@/components/academic/StudentAttendanceWorkspace";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Presença — Projeto Axioma",
  description: "Cadastro do celular que marca a presença e frequência do aluno.",
};

export default function PainelPresencaPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <StudentAttendanceWorkspace />
      </main>
      <Footer />
    </>
  );
}
