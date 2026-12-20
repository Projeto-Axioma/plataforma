import Image from "next/image";
import Link from "next/link";
import Peca, { type FormaDaPeca } from "@/components/Peca";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";
import { getFallbackPublicEdition, type PublicEditionView } from "@/lib/edition";

const HERO_FACTS: Array<{
  destaque: string;
  complemento: string;
  forma: FormaDaPeca;
  classes: string;
}> = [
  {
    destaque: "100%",
    complemento: "gratuito",
    forma: "circulo",
    classes: "h-9 w-9 text-fisica",
  },
  {
    destaque: "Presencial",
    complemento: "no IMPA Tech",
    forma: "arco",
    classes: "h-9 w-[1.8rem] text-computacao",
  },
  {
    destaque: "Sábados",
    complemento: "8h30 às 12h30",
    forma: "semicirculo",
    classes: "h-[1.4rem] w-11 text-dados",
  },
  {
    destaque: "Mentoria",
    complemento: "da graduação",
    forma: "folha",
    classes: "h-9 w-9 text-primary",
  },
];

export default function Hero({
  edition = getFallbackPublicEdition(),
}: {
  edition?: PublicEditionView;
}) {
  const foto = MEDIA_SLOTS_BY_ID.hero;
  const selo = edition.registrationBadge;

  return (
    <section
      id="inicio"
      className="overflow-hidden px-4 pb-14 pt-8 sm:px-6 lg:px-12 lg:pb-20 lg:pt-12"
    >
      <div className="mx-auto max-w-pagina">
        <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12 lg:gap-8">
          <div className="lg:col-span-7">
            <p className="rotulo items-start">
              <span aria-hidden="true" className="mt-1 flex items-end gap-1">
                <Peca forma="quarto" className="h-4 w-4 text-primary" />
                <Peca forma="circulo" className="h-4 w-4 text-fisica" />
              </span>
              <span>
                Extensão do IMPA Tech ·{" "}
                {selo.charAt(0).toLowerCase() + selo.slice(1)}
              </span>
            </p>

            <h1 className="mt-5 max-w-[13ch] font-display text-[2.75rem] font-semibold leading-[1.04] tracking-tight text-text sm:text-6xl lg:text-[4.25rem]">
              Matemática universitária para estudantes do 8º ano do fundamental ao 3º ano do médio
            </h1>

            <p className="mt-7 max-w-xl text-lg leading-relaxed text-text sm:text-xl sm:leading-relaxed">
              O Projeto Axioma oferece aulas gratuitas e presenciais no Rio de
              Janeiro para jovens com interesse em ciências exatas e aproxima
              o raciocínio formal da graduação desde os primeiros anos de
              formação.
            </p>

            <div className="mt-9 flex flex-wrap items-center gap-4">
              <Link href="/catalogo" className="botao botao-principal">
                Conhecer os cursos
              </Link>
              <Link href="/selecao" className="botao botao-contorno">
                {edition.registrationOpen ? "Inscrições abertas" : "Como participar"}
              </Link>
            </div>
          </div>

          {/* Foto em gota, com as linhas de construção do compasso. Só aqui, no topo. */}
          <div className="lg:col-span-5">
            <div className="relative mx-auto aspect-square w-full max-w-[21rem] sm:max-w-[26rem] lg:max-w-[30rem]">
              <svg
                aria-hidden="true"
                focusable="false"
                viewBox="0 0 400 400"
                fill="none"
                className="absolute inset-0 h-full w-full overflow-visible text-secondary/30"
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
                    priority
                    sizes="(max-width: 1024px) 80vw, 36vw"
                    className="object-cover object-[78%_62%]"
                  />
                )}
              </div>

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
        </div>

        <ul className="mt-14 grid grid-cols-2 gap-x-6 gap-y-7 lg:mt-16 lg:grid-cols-4">
          {HERO_FACTS.map((fato) => (
            <li key={fato.destaque} className="flex items-center gap-3.5">
              <span className="flex w-11 shrink-0 items-center justify-start">
                <Peca forma={fato.forma} className={fato.classes} />
              </span>
              <span className="min-w-0 leading-tight">
                <span className="block font-display text-xl font-semibold text-text">
                  {fato.destaque}
                </span>
                <span className="block text-base text-text">
                  {fato.complemento}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
