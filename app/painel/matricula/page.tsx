import type { Metadata } from "next";
import EnrollmentWorkspace from "@/components/EnrollmentWorkspace";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Convocação e Matrícula — Projeto Axioma",
  description:
    "Envio e validação dos documentos obrigatórios para confirmação de matrícula no Projeto Axioma.",
};

export default function PainelMatriculaPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <EnrollmentWorkspace />
      </main>
      <Footer />
    </>
  );
}
