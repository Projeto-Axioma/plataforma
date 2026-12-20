import Image from "next/image";
import Link from "next/link";
import Peca from "@/components/Peca";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";
import type { PublicEditionView } from "@/lib/edition";

export default function Hero({ edition }: { edition: PublicEditionView }) {
  const foto = MEDIA_SLOTS_BY_ID.hero;

  return (
    <section
      id="inicio"
      className="overflow-clip px-4 pt-2.5 pb-8 sm:px-6 md:py-12 lg:px-12 xl:py-14"
    >
      <div className="mx-auto grid max-w-pagina items-center gap-5 md:grid-cols-[1.15fr_1fr] md:gap-10">
        <div>
          <Link
            href="/selecao"
            className="selo-link rotulo sr-only md:not-sr-only md:inline-flex"
          >
            <span className="flex shrink-0 gap-1">
              <Peca forma="quarto" className="size-4 text-primary" />
              <Peca forma="circulo" className="size-4 text-fisica" />
            </span>
            {edition.registrationBadge}
            <span aria-hidden="true" className="selo-seta">→</span>
          </Link>

          <h1 className="mt-0 max-w-[7em] font-display text-[clamp(2.25rem,10vw,2.75rem)] font-semibold leading-[1.04] tracking-tight md:mt-4 md:leading-[1.02] md:text-[clamp(3.25rem,6vw,5.25rem)]">
            Matemática universitária{" "}
            <span className="block text-secondary">aos sábados</span>
          </h1>

          <p className="mt-3 max-w-[42ch] text-[1.0625rem] leading-snug lg:mt-6 lg:text-xl">
            Aulas presenciais e gratuitas no IMPA&nbsp;Tech, no Rio, para
            estudantes do 8º&nbsp;ano do fundamental ao 3º&nbsp;ano do médio.
          </p>

          <div className="mt-5 flex flex-wrap items-center gap-3 md:mt-6 lg:mt-8 lg:gap-4">
            <Link
              href="/selecao"
              className="botao botao-principal px-4 max-sm:text-base lg:px-7"
            >
              {edition.registrationOpen
                ? "Como se inscrever"
                : edition.examOpen
                  ? "Sobre a prova"
                  : "Como participar"}
            </Link>
            <Link
              href="/catalogo"
              className="botao botao-contorno px-4 max-sm:text-base lg:px-7"
            >
              Ver cursos
            </Link>
          </div>
        </div>

        {/* Foto em gota, com as linhas de construção do compasso. */}
        <div className="relative order-first mx-auto aspect-square w-[min(70vw,17rem)] md:order-none md:mr-[4%] md:w-[94%] md:max-w-[32rem]">
          <svg
            aria-hidden="true"
            focusable="false"
            viewBox="0 0 400 400"
            fill="none"
            className="absolute inset-0 h-full w-full overflow-visible text-secondary/40 [stroke-width:1.5] md:text-secondary/30 md:[stroke-width:1]"
          >
            <circle
              cx="200"
              cy="200"
              r="199"
              pathLength={1}
              stroke="currentColor"
              className="compasso-linha"
            />
            <circle
              cx="232"
              cy="200"
              r="199"
              pathLength={1}
              stroke="currentColor"
              className="compasso-linha compasso-linha-2"
            />
            <line
              x1="-44"
              y1="200"
              x2="476"
              y2="200"
              pathLength={1}
              stroke="currentColor"
              className="compasso-linha compasso-linha-3"
            />
          </svg>

          <div className="compasso-foto absolute inset-[5.5%] overflow-hidden rounded-full rounded-tr-none bg-background">
            {foto.src && (
              <Image
                src={foto.src}
                alt={foto.alt}
                fill
                loading="eager"
                fetchPriority="high"
                sizes="(max-width: 767px) min(62vw, 242px), (max-width: 1440px) 34vw, 32vw"
                className="object-cover object-[78%_62%]"
              />
            )}
          </div>

          {/* Mesmo destino do selo acima, que é o lido pelo leitor de tela e pelo teclado. */}
          <Link
            href="/selecao"
            aria-hidden="true"
            tabIndex={-1}
            className="selo-link rotulo absolute bottom-[3%] -left-[14%] rounded-[0.9rem] rounded-tr-none border border-secondary/25 bg-surface px-2.5 py-1 text-[0.875rem] shadow-[0_4px_14px_-6px] shadow-text/35 md:hidden"
          >
            <span className="flex shrink-0 gap-1">
              <Peca forma="quarto" className="size-3 text-primary" />
              <Peca forma="circulo" className="size-3 text-fisica" />
            </span>
            {edition.registrationBadge}
            <span aria-hidden="true" className="selo-seta">→</span>
          </Link>

          <Peca
            forma="quarto"
            className="compasso-quarto absolute right-[-4%] top-[2%] h-[21%] w-[21%] text-dados"
          />
          <Peca
            forma="circulo"
            className="compasso-circulo absolute bottom-[4%] right-[-2%] h-[26%] w-[26%] text-fisica"
          />
        </div>
      </div>
    </section>
  );
}
