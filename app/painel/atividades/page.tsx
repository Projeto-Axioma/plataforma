import type { Metadata } from "next";
import { Suspense } from "react";
import ActivitiesWorkspace from "@/components/activities/ActivitiesWorkspace";
import Footer from "@/components/Footer";
import { PainelCarregando } from "@/components/painel/PainelUI";

export const metadata: Metadata = {
  title: "Atividades online — Projeto Axioma",
  description:
    "Listas, testes e provas que a turma responde pelo site, ligadas à planilha de notas.",
};

export default function PainelAtividadesPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <Suspense
          fallback={<PainelCarregando texto="Carregando as atividades..." />}
        >
          <ActivitiesWorkspace />
        </Suspense>
      </main>
      <Footer />
    </>
  );
}
