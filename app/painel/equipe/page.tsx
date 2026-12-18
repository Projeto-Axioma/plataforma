import type { Metadata } from "next";
import Footer from "@/components/Footer";
import TeamProfilesWorkspace from "@/components/TeamProfilesWorkspace";

export const metadata: Metadata = {
  title: "Perfis da página Equipe — Projeto Axioma",
  description:
    "Revisão, publicação e auditoria dos perfis que aparecem na página Equipe do site.",
  robots: { index: false, follow: false },
};

export default function PainelEquipePage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <TeamProfilesWorkspace />
      </main>
      <Footer />
    </>
  );
}
