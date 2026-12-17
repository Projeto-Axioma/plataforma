import type { Metadata } from "next";
import Footer from "@/components/Footer";
import TeamDirectory from "@/components/TeamDirectory";

export const metadata: Metadata = {
  title: "Equipe — Projeto Axioma",
  description:
    "Conheça a coordenação, os professores e a equipe de organização do Projeto Axioma no IMPA Tech.",
};

export default function EquipePage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <TeamDirectory />
      </main>
      <Footer />
    </>
  );
}
