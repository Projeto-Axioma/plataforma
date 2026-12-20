import type { Metadata } from "next";
import Footer from "@/components/Footer";
import TeamDirectory from "@/components/TeamDirectory";
import { TEAM_PAGE_GROUPS } from "@/config/team";
import { getTeamMembers } from "@/lib/team";

export const metadata: Metadata = {
  title: "Equipe — Projeto Axioma",
  description:
    "Conheça a coordenação, a equipe fundadora, os docentes e monitores dos cursos, a organização e os ex-membros do Projeto Axioma no IMPA Tech.",
};

// Os perfis vêm da API; a página é refeita no máximo a cada 1 minuto (e na hora ao publicar no painel).
// Mantenha igual a TEAM_REVALIDATE_SECONDS em lib/team.ts.
export const revalidate = 60;

export default async function EquipePage() {
  const members = await getTeamMembers();

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <TeamDirectory groups={TEAM_PAGE_GROUPS} members={members} />
      </main>
      <Footer />
    </>
  );
}
