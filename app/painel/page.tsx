import type { Metadata } from "next";
import Footer from "@/components/Footer";
import PortalShell from "@/components/PortalShell";

export const metadata: Metadata = {
  title: "Painel — Projeto Axioma",
  description:
    "Área autenticada da plataforma digital do Projeto Axioma no IMPA Tech.",
};

export default function PainelPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <PortalShell />
      </main>
      <Footer />
    </>
  );
}
