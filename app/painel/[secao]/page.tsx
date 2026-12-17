import type { Metadata } from "next";
import Footer from "@/components/Footer";
import PortalModuleView from "@/components/PortalModuleView";

export const metadata: Metadata = {
  title: "Área Autenticada — Projeto Axioma",
  description:
    "Módulos operacionais e acadêmicos da plataforma digital do Projeto Axioma.",
};

interface PainelSecaoPageProps {
  params: Promise<{ secao: string }>;
}

export default async function PainelSecaoPage({
  params,
}: PainelSecaoPageProps) {
  const { secao } = await params;

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <PortalModuleView secao={secao} />
      </main>
      <Footer />
    </>
  );
}
