import type { Metadata } from "next";
import { Suspense } from "react";
import AttendanceStaffWorkspace from "@/components/academic/AttendanceStaffWorkspace";
import Footer from "@/components/Footer";
import { PainelCarregando } from "@/components/painel/PainelUI";

export const metadata: Metadata = {
  title: "Chamada — Projeto Axioma",
  description:
    "Chamada de cada turma, pelo celular dos alunos e à mão, na mesma lista.",
};

export default function PainelChamadaPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <Suspense
          fallback={<PainelCarregando texto="Carregando a chamada..." />}
        >
          <AttendanceStaffWorkspace />
        </Suspense>
      </main>
      <Footer />
    </>
  );
}
