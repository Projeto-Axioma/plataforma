"use client";

import Link from "next/link";
import Footer from "@/components/Footer";

interface EquipeErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function EquipeError({ reset }: EquipeErrorProps) {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:py-24">
          <div className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-8">
            <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
              Página Equipe · Projeto Axioma
            </p>
            <h1 className="mt-2 font-display text-2xl font-bold text-secondary sm:text-3xl">
              Não foi possível carregar os perfis da equipe agora
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-text/80 sm:text-base">
              O servidor da plataforma pode estar acordando ou passando por uma
              instabilidade momentânea. Tente novamente em alguns segundos.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={reset}
                className="rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-primary"
              >
                Tentar novamente
              </button>
              <Link
                href="/"
                className="rounded-lg border border-secondary/25 bg-background px-4 py-2 text-sm font-semibold text-secondary transition-colors hover:border-primary hover:text-primary"
              >
                Voltar para a página inicial
              </Link>
            </div>
          </div>
        </div>
      </main>
      <Footer />
    </>
  );
}
