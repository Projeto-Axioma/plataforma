import type { Metadata } from "next";
import AuditWorkspace from "@/components/AuditWorkspace";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Auditoria Administrativa — Projeto Axioma",
  description:
    "Trilha de auditoria de operações críticas e governança da plataforma do Projeto Axioma.",
  robots: { index: false, follow: false },
};

export default function PainelAuditoriaPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <AuditWorkspace />
      </main>
      <Footer />
    </>
  );
}
