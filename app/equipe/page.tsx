import type { Metadata } from "next";
import Footer from "@/components/Footer";
import TeamDirectory from "@/components/TeamDirectory";
import { TEAM_GROUPS } from "@/config/team";
import { getTeamMembers } from "@/lib/team";

export const metadata: Metadata = {
  title: "Equipe — Projeto Axioma",
  description:
    "Conheça a coordenação, os professores, a organização, os fundadores e os ex-membros do Projeto Axioma no IMPA Tech.",
};

// Os perfis vêm da API; a página é refeita no máximo a cada 10 minutos.
// Mantenha igual a TEAM_REVALIDATE_SECONDS em lib/team.ts.
export const revalidate = 600;

export default async function EquipePage() {
  const members = await getTeamMembers();

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <TeamDirectory groups={TEAM_GROUPS} members={members} />
      </main>
      <Footer />
    </>
  );
}
