"use client";

import FooterContent from "@/components/FooterContent";

/** O site ainda não tinha guardado este texto, e a API não respondeu a tempo. */
export default function PostError({ retry }: { retry: () => void }) {
  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-surface px-4 py-16 text-text sm:px-6 lg:px-12 lg:py-24"
      >
        <div className="mx-auto max-w-pagina">
          <h1 className="font-display text-4xl font-semibold leading-[1.06] tracking-tight sm:text-5xl">
            Não foi possível abrir o texto agora
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed">
            O servidor pode levar até um minuto para responder. Espere um pouco e
            tente de novo.
          </p>
          <button
            type="button"
            onClick={() => retry()}
            className="botao botao-principal mt-8"
          >
            Tentar de novo
          </button>
        </div>
      </main>
      <FooterContent showBlog />
    </>
  );
}
