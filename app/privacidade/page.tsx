import type { Metadata } from "next";
import Footer from "@/components/Footer";
import PrivacyNotice from "@/components/PrivacyNotice";

export const metadata: Metadata = {
  title: "Privacidade — Projeto Axioma",
  description:
    "Quais dados pessoais o Projeto Axioma coleta, para que servem, quem pode ver, por quanto tempo ficam guardados e como pedir acesso ou apagamento.",
};

export default function PrivacidadePage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <PrivacyNotice />
      </main>
      <Footer />
    </>
  );
}
