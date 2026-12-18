import type { Metadata } from "next";
import Link from "next/link";
import Footer from "@/components/Footer";
import RegisterForm from "@/components/RegisterForm";
import { EDITION_CONFIG } from "@/config/edition";

export const metadata: Metadata = {
  title: "Cadastro — Projeto Axioma",
  description:
    "Crie sua conta de candidato ou visitante para acompanhar o processo seletivo e as atividades do Projeto Axioma.",
};

export default function CadastroPage() {
  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-surface px-4 py-12 text-text sm:px-6 lg:px-12 lg:py-20"
      >
        <div className="mx-auto max-w-xl">
          <Link
            href="/entrar"
            className="inline-flex items-center gap-2 text-sm font-medium text-secondary transition-colors hover:text-text"
          >
            Voltar para Entrar
          </Link>

          <p className="mt-6 text-sm font-medium text-secondary">
            Cadastro de candidato · {EDITION_CONFIG.editionLabel}
          </p>
          <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-text sm:text-4xl">
            Criar conta na plataforma
          </h1>
          <p className="mt-3 text-base leading-relaxed text-text">
            Sua conta inicia com perfil público/candidato e passa para a área do
            aluno automaticamente após confirmação de matrícula.
          </p>

          <div className="mt-8">
            <RegisterForm />
          </div>
        </div>
      </main>
      <Footer />
    </>
  );
}
