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
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:py-24">
          <div className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8">
            <p className="text-sm font-medium text-secondary">
              Página Equipe · Projeto Axioma
            </p>
            <h1 className="mt-2 font-display text-2xl font-semibold text-text sm:text-3xl">
              Não foi possível carregar os perfis da equipe agora
            </h1>
            <p className="mt-3 text-base leading-relaxed text-text">
              O servidor da plataforma pode estar acordando ou passando por uma
              instabilidade momentânea. Tente novamente em alguns segundos.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={reset}
                className="botao botao-principal botao-pequeno"
              >
                Tentar novamente
              </button>
              <Link href="/" className="botao botao-contorno botao-pequeno">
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
