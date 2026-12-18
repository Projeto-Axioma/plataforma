import type { Metadata } from "next";
import Footer from "@/components/Footer";
import TeamDirectory from "@/components/TeamDirectory";

export const metadata: Metadata = {
  title: "Equipe — Projeto Axioma",
  description:
    "Conheça a coordenação, os docentes e monitores dos cursos e a equipe de organização do Projeto Axioma no IMPA Tech.",
};

export default function EquipePage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <TeamDirectory />
      </main>
      <Footer />
    </>
  );
}
