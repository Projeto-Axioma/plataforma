import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import AuthLoginPanel from "@/components/AuthLoginPanel";
import Footer from "@/components/Footer";
import { EDITION_CONFIG } from "@/config/edition";

export const metadata: Metadata = {
  title: "Entrar — Projeto Axioma",
  description:
    "Acesso à área de estudantes, candidatos, equipe, coordenação e supervisão do Projeto Axioma no IMPA Tech.",
};

export default function EntrarPage() {
  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-surface px-4 py-12 text-text sm:px-6 lg:px-12 lg:py-20"
      >
        <div className="mx-auto max-w-4xl">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-sm font-medium text-secondary transition-colors hover:text-text"
          >
            Voltar ao início
          </Link>

          <p className="mt-6 text-sm font-medium text-secondary">
            Área de acesso · {EDITION_CONFIG.editionLabel}
          </p>
          <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-text sm:text-5xl">
            Acesso à plataforma
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-text sm:text-lg">
            Entre com sua conta para acompanhar o processo seletivo, acessar a
            área do aluno ou gerenciar as atividades da equipe no IMPA Tech.
          </p>

          <div className="mt-10">
            <Suspense
              fallback={
                // Reserva a altura do painel que vai entrar, para o rodapé não saltar.
                <div className="min-h-[48rem] rounded-tr-[2rem] border border-secondary/15 bg-background p-6 text-sm text-secondary md:min-h-[27.5rem]">
                  Carregando opções de acesso...
                </div>
              }
            >
              <AuthLoginPanel />
            </Suspense>
          </div>

          <p className="mt-8 text-sm text-text">
            Dúvidas sobre acesso ou matrículas? Escreva para{" "}
            <a
              href={`mailto:${EDITION_CONFIG.email}`}
              className="font-semibold text-secondary underline decoration-secondary decoration-2 underline-offset-4 hover:text-text"
            >
              {EDITION_CONFIG.email}
            </a>
            .
          </p>
        </div>
      </main>
      <Footer />
    </>
  );
}
