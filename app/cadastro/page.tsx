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
        className="flex-1 bg-background px-4 py-12 text-text sm:px-6 lg:py-20"
      >
        <div className="mx-auto max-w-xl">
          <Link
            href="/entrar"
            className="inline-flex items-center gap-2 font-mono text-xs font-medium text-secondary/80 transition-colors hover:text-primary"
          >
            <span aria-hidden="true">←</span>
            Voltar para Entrar
          </Link>

          <p className="mt-6 font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Cadastro de candidato · {EDITION_CONFIG.editionLabel}
          </p>
          <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Criar conta na plataforma
          </h1>
          <p className="mt-3 text-base leading-relaxed text-text/80">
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
