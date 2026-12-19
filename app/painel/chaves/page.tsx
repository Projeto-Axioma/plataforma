import type { Metadata } from "next";
import ApiKeysWorkspace from "@/components/ApiKeysWorkspace";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Chaves de API e MCP — Projeto Axioma",
  description:
    "Emissão e revogação de chaves pessoais de API para conectar agentes de IA ao servidor axioma-mcp.",
  robots: { index: false, follow: false },
};

export default function PainelChavesPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <ApiKeysWorkspace />
      </main>
      <Footer />
    </>
  );
}
