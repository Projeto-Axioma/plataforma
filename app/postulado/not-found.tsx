import Link from "next/link";
import Footer from "@/components/Footer";

export default function PostNotFound() {
  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-surface px-4 py-16 text-text sm:px-6 lg:px-12 lg:py-24"
      >
        <div className="mx-auto max-w-pagina">
          <h1 className="font-display text-4xl font-semibold leading-[1.06] tracking-tight sm:text-5xl">
            Este texto não está no ar
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed">
            Ele pode ter saído do ar para uma correção, ou o endereço pode ter
            sido copiado pela metade.
          </p>
          <Link href="/postulado" className="botao botao-principal mt-8">
            Ver todos os textos
          </Link>
        </div>
      </main>
      <Footer />
    </>
  );
}
