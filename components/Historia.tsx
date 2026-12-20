import Link from "next/link";
import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import Reveal from "@/components/Reveal";
import {
  HISTORIA_CONQUISTAS,
  HISTORIA_FAZER_INTRODUCAO,
  HISTORIA_FAZER_TITULO,
  HISTORIA_FECHAMENTO,
  HISTORIA_INTRODUCAO,
  HISTORIA_MARCOS,
  HISTORIA_NUMEROS,
  HISTORIA_TITULO,
} from "@/data/historia";
import type { MediaAccent } from "@/types";

const COR_DA_PECA: Record<MediaAccent, string> = {
  primary: "text-primary",
  secondary: "text-secondary",
  computacao: "text-computacao",
  dados: "text-dados",
  fisica: "text-fisica",
};

export default function Historia() {
  return (
    <>
      <section
        id="nossa-historia"
        aria-labelledby="titulo-nossa-historia"
        className="px-4 py-14 sm:px-6 lg:px-12 lg:py-20"
      >
        <div className="mx-auto max-w-pagina">
          <Friso variante={3} />
          <h2
            id="titulo-nossa-historia"
            className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl"
          >
            {HISTORIA_TITULO}
          </h2>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
            {HISTORIA_INTRODUCAO}
          </p>

          <ol className="mt-12">
            {HISTORIA_MARCOS.map((marco, index) => {
              const ultimo = index === HISTORIA_MARCOS.length - 1;
              return (
                <li key={marco.id} className="group relative flex gap-4 sm:gap-6">
                  {/* Trilho: um ponto (círculo do logo) por marco, ligado por um fio. */}
                  <div className="flex w-7 shrink-0 flex-col items-center">
                    <Peca
                      forma={marco.proximo ? "quarto" : "circulo"}
                      giro={marco.proximo ? 90 : 0}
                      className={`peca-gira mt-1 h-7 w-7 shrink-0 ${COR_DA_PECA[marco.accent]}`}
                    />
                    {!ultimo && (
                      <span
                        aria-hidden="true"
                        className="mt-2 w-0.5 flex-1 bg-secondary/25"
                      />
                    )}
                  </div>

                  <Reveal
                    className={`grid min-w-0 flex-1 grid-cols-1 items-start gap-6 lg:grid-cols-12 lg:items-stretch lg:gap-10 ${ultimo ? "" : "pb-14"}`}
                  >
                    <div className="lg:col-span-8">
                      <p className="font-display text-base font-medium text-secondary">
                        {marco.quando}
                        {marco.proximo && (
                          <span className="etiqueta ml-3 border-dados/50 bg-dados/12 align-middle text-secondary">
                            Próximo passo
                          </span>
                        )}
                      </p>
                      <h3 className="mt-1 font-display text-2xl font-semibold leading-tight text-text">
                        {marco.titulo}
                      </h3>
                      <p className="mt-3 text-[1.0625rem] leading-relaxed text-text">
                        {marco.texto}
                      </p>
                    </div>
                    <div className="max-w-sm lg:col-span-4 lg:max-w-none">
                      <EditorialMediaFrame
                        slot={{
                          src: marco.imagem.src,
                          alt: marco.imagem.alt,
                          title: marco.imagem.legenda,
                          caption: marco.imagem.alt,
                        }}
                        aspectClass="aspect-[4/3] lg:aspect-auto lg:min-h-40 lg:flex-1"
                        className="lg:h-full"
                        sizes="(max-width: 1024px) 90vw, 28vw"
                      />
                    </div>
                  </Reveal>
                </li>
              );
            })}
          </ol>
        </div>
      </section>

      <section
        id="o-que-ja-fizemos"
        aria-labelledby="titulo-o-que-ja-fizemos"
        className="px-4 pb-16 pt-4 sm:px-6 lg:px-12 lg:pb-24"
      >
        <div className="mx-auto max-w-pagina">
          <Friso variante={0} />
          <h2
            id="titulo-o-que-ja-fizemos"
            className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl"
          >
            {HISTORIA_FAZER_TITULO}
          </h2>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
            {HISTORIA_FAZER_INTRODUCAO}
          </p>

          <ul className="mt-12 grid grid-cols-1 gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
            {HISTORIA_NUMEROS.map((numero) => (
              <li key={numero.id} className="border-t-2 border-secondary pt-5">
                <Peca
                  forma="circulo"
                  className={`h-5 w-5 ${COR_DA_PECA[numero.accent]}`}
                />
                <p className="mt-4 font-display text-5xl font-semibold leading-none tracking-tight text-text">
                  {numero.valor}
                </p>
                <p className="mt-3 font-display text-xl font-semibold leading-tight text-text">
                  {numero.rotulo}
                </p>
                <p className="mt-1.5 text-base leading-relaxed text-text">
                  {numero.detalhe}
                </p>
              </li>
            ))}
          </ul>

          <div className="mt-14 grid grid-cols-1 items-start gap-10 lg:grid-cols-12 lg:gap-12">
            <ul className="space-y-4 lg:col-span-7">
              {HISTORIA_CONQUISTAS.map((item) => (
                <li key={item} className="group flex items-start gap-3.5">
                  <Peca
                    forma="quarto"
                    className="peca-gira mt-1.5 h-4 w-4 shrink-0 text-primary"
                  />
                  <span className="text-[1.0625rem] leading-relaxed text-text">
                    {item}
                  </span>
                </li>
              ))}
            </ul>

            <div className="painel-escuro p-8 sm:p-10 lg:col-span-5">
              <p className="font-display text-2xl font-semibold leading-snug text-white">
                {HISTORIA_FECHAMENTO}
              </p>
              <div className="mt-7 flex flex-wrap items-center gap-4">
                <Link href="/selecao" className="botao botao-claro">
                  Ver como participar
                </Link>
                <Link
                  href="/equipe"
                  className="link-texto !text-white hover:!text-alternative"
                >
                  Conhecer a equipe
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
