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
        className="flex-1 bg-background px-4 py-12 text-text sm:px-6 lg:py-20"
      >
        <div className="mx-auto max-w-4xl">
          <Link
            href="/"
            className="inline-flex items-center gap-2 font-mono text-xs font-medium text-secondary/80 transition-colors hover:text-primary"
          >
            <span aria-hidden="true">←</span>
            Voltar ao início
          </Link>

          <p className="mt-6 font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Área autenticada · {EDITION_CONFIG.editionLabel}
          </p>
          <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-5xl">
            Acesso à plataforma
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-text/80 sm:text-lg">
            Entre com sua conta para acompanhar o processo seletivo, acessar a
            área do aluno ou operar as frentes da equipe no IMPA Tech.
          </p>

          <div className="mt-10">
            <Suspense
              fallback={
                <div className="rounded-2xl border border-secondary/15 bg-surface p-6 text-sm text-secondary/75">
                  Carregando opções de acesso...
                </div>
              }
            >
              <AuthLoginPanel />
            </Suspense>
          </div>

          <p className="mt-8 text-sm text-text/75">
            Dúvidas sobre acesso ou matrículas? Escreva para{" "}
            <a
              href={`mailto:${EDITION_CONFIG.email}`}
              className="font-mono font-semibold text-secondary underline decoration-primary decoration-2 underline-offset-4 hover:text-primary"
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
