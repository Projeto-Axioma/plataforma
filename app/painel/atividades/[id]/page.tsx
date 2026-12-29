import type { Metadata } from "next";
import { redirect } from "next/navigation";
import ActivityWorkspace from "@/components/activities/ActivityWorkspace";
import Footer from "@/components/Footer";
import { isUuid } from "@/lib/uuid";

export const metadata: Metadata = {
  title: "Atividade — Projeto Axioma",
  description: "Questões, regras e respostas de uma atividade online.",
};

export default async function PainelAtividadePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!isUuid(id)) redirect("/painel/atividades");

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <ActivityWorkspace key={id} activityId={id} />
      </main>
      <Footer />
    </>
  );
}
