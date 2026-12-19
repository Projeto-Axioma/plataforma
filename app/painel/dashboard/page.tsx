import type { Metadata } from "next";
import DashboardWorkspace from "@/components/DashboardWorkspace";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Dashboard Consolidado — Projeto Axioma",
  description:
    "Painel estatístico em tempo real com distribuição de notas, evolução de frequência, funil de permanência, horas de extensão e comparação entre edições.",
  robots: { index: false, follow: false },
};

export default function PainelDashboardPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <DashboardWorkspace />
      </main>
      <Footer />
    </>
  );
}
