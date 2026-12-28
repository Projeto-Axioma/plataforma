import Peca from "@/components/Peca";
import { EDITION_CONFIG } from "@/config/edition";

const { location } = EDITION_CONFIG;

const INFORMACOES = [
  {
    titulo: "8h30 às 12h30",
    descricao: "Um encontro semanal, aos sábados, ao longo do semestre.",
    marca: <Peca forma="semicirculo" className="h-4 w-8 text-dados" />,
  },
  {
    titulo: "No IMPA Tech",
    descricao: (
      <>
        <span className="block">
          {location.campus}, {location.neighborhood}
        </span>
        <a href={location.mapsUrl} className="link-texto">
          {location.street}
        </a>
      </>
    ),
    marca: <Peca forma="arco" className="h-7 w-6 text-computacao" />,
  },
  {
    titulo: "Aulas gratuitas",
    descricao:
      "O transporte até o campus do IMPA Tech é de responsabilidade dos alunos.",
    marca: <Peca forma="circulo" className="size-6 text-fisica" />,
  },
  {
    titulo: "Com monitoria",
    descricao:
      "Monitores da graduação do IMPA Tech ajudam os alunos do projeto a resolverem problemas e construírem demonstrações.",
    marca: <Peca forma="folha" className="size-7 text-primary" />,
  },
];

export default function HowItWorks() {
  return (
    <section id="como-funciona" className="px-4 pb-10 sm:px-6 lg:px-12 lg:pb-14">
      <div className="mx-auto max-w-pagina border-t border-secondary/30 pt-7 lg:pt-9">
        <h2 className="mb-6 font-display text-3xl font-semibold sm:sr-only">
          Como funciona
        </h2>
        <dl className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4 xl:gap-8">
          {INFORMACOES.map(({ titulo, descricao, marca }) => (
            <div key={titulo}>
              <dt className="flex items-center gap-3 font-display text-xl font-semibold leading-tight xl:text-2xl">
                <span className="flex h-7 w-8 shrink-0 items-end sm:w-auto">{marca}</span>
                {titulo}
              </dt>
              <dd className="mt-2 pl-11 text-base leading-normal sm:pl-0 lg:text-[1.0625rem]">
                {descricao}
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
