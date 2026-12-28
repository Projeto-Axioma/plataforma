import CourseCalendar from "@/components/CourseCalendar";
import CourseFigure from "@/components/CourseFigure";
import CourseIndex from "@/components/CourseIndex";
import Friso from "@/components/Friso";
import IndicadorAbstracao from "@/components/IndicadorAbstracao";
import FormatosDeAula from "@/components/FormatosDeAula";
import { MINICOURSE_PERIODS } from "@/data/schedule";
import {
  courseAnchor,
  datesOf,
  minicoursesInOrder,
  saturdayIndex,
  saturdaysOf,
} from "@/lib/schedule";
import type {
  CourseCatalogResult,
  CourseItem,
  MinicoursePeriod,
  ScheduleBlock,
} from "@/types";

interface CourseCatalogProps {
  catalog: CourseCatalogResult;
}

/**
 * O bloco de sincronização do catálogo é uma dica para quem desenvolve o site.
 * O Next troca `process.env.NODE_ENV` por "production" no `next build` (e no
 * `next start`), então em produção a condição vira falsa e o bloco não entra
 * na página.
 */
const MOSTRAR_DICAS_DEV = process.env.NODE_ENV !== "production";

const MESES = [
  "janeiro",
  "fevereiro",
  "março",
  "abril",
  "maio",
  "junho",
  "julho",
  "agosto",
  "setembro",
  "outubro",
  "novembro",
  "dezembro",
];

function lista(itens: string[]): string {
  if (itens.length <= 1) return itens.join("");
  return `${itens.slice(0, -1).join(", ")} e ${itens[itens.length - 1]}`;
}

/** "Abertura em 13 de março. Testes em 15 de maio, 10 de julho e 17 de julho." */
function aberturaETestes(period: MinicoursePeriod): string {
  const sabados = saturdaysOf(period);
  const dia = (bloco: ScheduleBlock) => {
    const data = sabados[saturdayIndex(period, bloco.start)];
    return `${data.getUTCDate()} de ${MESES[data.getUTCMonth()]}`;
  };
  const abertura = period.blocks.find((bloco) => bloco.kind === "abertura");
  const testes = period.blocks.filter((bloco) => bloco.kind === "avaliacao");
  const frases: string[] = [];
  if (abertura) frases.push(`Abertura em ${dia(abertura)}.`);
  if (testes.length) frases.push(`Testes em ${lista(testes.map(dia))}.`);
  return frases.join(" ");
}

function VoltarAoIndice() {
  return (
    <a
      href="#indice-cursos"
      className="link-texto mt-6 inline-flex min-h-11 items-center"
    >
      Voltar ao índice de cursos
    </a>
  );
}

/** A ilustração acompanha o título sem estreitar a coluna da ementa no celular. */
function Ficha({
  curso,
  ciclo,
}: {
  curso: CourseItem;
  ciclo?: MinicoursePeriod;
}) {
  const Titulo = ciclo ? "h4" : "h3";
  return (
    <article
      id={courseAnchor(curso.slug, ciclo)}
      tabIndex={-1}
      className="flex h-full min-w-0 flex-col border-t-2 border-secondary/20 pt-5 target:border-fisica"
    >
      <div className={`flex items-center gap-4 ${ciclo ? "" : "md:block"}`}>
        <div
          className={`flex size-20 shrink-0 items-center justify-center rounded-tr-3xl bg-background sm:size-24 ${ciclo ? "" : "md:mb-5 md:aspect-[2/1] md:h-auto md:w-full md:rounded-tr-[3rem]"}`}
        >
          <CourseFigure slug={curso.slug} className="h-[80%] w-auto" />
        </div>
        <div className="min-w-0">
          {!ciclo && <p className="rotulo mb-1">{curso.area}</p>}
          <Titulo
            className={`font-display font-semibold leading-tight ${ciclo ? "text-2xl" : "text-[1.65rem] lg:text-3xl"}`}
          >
            {curso.title}
          </Titulo>
          {ciclo && (
            <p className="mt-1 font-display text-base font-medium text-secondary">
              {datesOf(ciclo, curso.slug)}
            </p>
          )}
        </div>
      </div>
      <p className="mb-2 mt-4 text-[1.0625rem] leading-normal">
        {curso.summary}
      </p>
      <div className="mt-auto">
        <IndicadorAbstracao
          curso={curso.title}
          nota={curso.abstraction}
          explicacao={curso.abstractionNote}
        />
      </div>
    </article>
  );
}

export default function CourseCatalog({ catalog }: CourseCatalogProps) {
  const porSlug: Record<string, CourseItem> = Object.fromEntries(
    catalog.courses.map((course) => [course.slug, course]),
  );
  const extensivos = catalog.courses.filter(
    (course) => course.modality === "extensivo",
  );
  const ciclos = MINICOURSE_PERIODS.map((period) => ({
    period,
    courses: minicoursesInOrder(period)
      .map((slug) => porSlug[slug])
      .filter(Boolean),
  }));

  return (
    <section
      id="catalogo"
      className="px-4 pb-12 pt-8 sm:px-6 lg:px-12 lg:pb-20 lg:pt-14"
    >
      <div className="mx-auto max-w-pagina">
        <Friso variante={0} />
        <h1 className="mt-5 font-display text-4xl font-semibold leading-[1.06] tracking-tight sm:text-6xl">
          Catálogo de cursos
        </h1>
        <p className="mt-4 max-w-[62ch] text-lg leading-normal sm:text-xl">
          Conheça os {extensivos.length} cursos longos e os{" "}
          {catalog.courses.length - extensivos.length} minicursos do Axioma e
          veja como são as aulas de sábado.
        </p>
        <CourseIndex grupos={[{ courses: extensivos }, ...ciclos]} />
        <FormatosDeAula />

        <h2
          id="cursos-longos"
          className="mt-12 font-display text-4xl font-semibold tracking-tight sm:text-5xl"
        >
          Cursos longos
        </h2>
        <p className="mt-4 max-w-[64ch] text-lg leading-normal">
          Previstos para o Ciclo 2027.1. Os cursos longos do Ciclo 2027.2 ainda
          não estão definidos.
        </p>
        <p className="mt-3 max-w-[70ch] text-base leading-normal text-secondary">
          A escala de abstração compara os cursos entre si. Quanto maior o
          número, mais teórico o enfoque. Selecione a nota de cada curso para
          ler a explicação.
        </p>
        <div className="mt-7 grid gap-7 md:grid-cols-3 md:gap-6 lg:gap-9">
          {extensivos.map((curso) => (
            <Ficha key={curso.slug} curso={curso} />
          ))}
        </div>
        <VoltarAoIndice />

        <h2
          id="minicursos"
          className="mt-12 font-display text-4xl font-semibold tracking-tight sm:text-5xl"
        >
          Minicursos
        </h2>
        <p className="mt-4 max-w-[66ch] text-lg leading-normal">
          Os minicursos são recomendados a quem está no começo ou ainda não tem
          uma base sólida em matemática. Cada ciclo tem sua sequência de temas.
          Você pode fazer os dois ciclos ou apenas um. O Ciclo 2027.2 continua o
          2027.1, mas não depende dele.
        </p>

        {ciclos.map(({ period, courses }) => (
          <section
            key={period.id}
            id={`semestre-${period.id}`}
            className="mt-10 border-t-2 border-secondary pt-6"
          >
            <h3 className="font-display text-3xl font-semibold leading-tight sm:text-4xl">
              {period.title}
            </h3>
            <p className="mt-3 max-w-[76ch] text-lg leading-normal">
              De {period.monthsLabel}. {aberturaETestes(period)}
            </p>
            {period.note && (
              <p className="mt-2 max-w-[76ch] text-base leading-normal text-secondary">
                {period.note}
              </p>
            )}

            <CourseCalendar period={period} courses={porSlug} />

            <ol className="grid gap-x-9 gap-y-7 md:grid-cols-2 lg:gap-x-14">
              {courses.map((curso) => (
                <li key={curso.slug}>
                  <Ficha curso={curso} ciclo={period} />
                </li>
              ))}
            </ol>
            <VoltarAoIndice />
          </section>
        ))}

        {/* Status e requisitos para sincronização automática do catálogo (só em desenvolvimento) */}
        {MOSTRAR_DICAS_DEV && (
          <details className="mt-16 border-t-2 border-dados pt-4 text-base">
            <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-3 text-text">
              <span>
                {catalog.source === "static"
                  ? `Vitrine estática com ${catalog.courses.length} cursos (${catalog.repoName})`
                  : `Sincronizado com ${catalog.repoName}`}
              </span>
              <span className="link-texto">
                Ver requisitos de sincronização
              </span>
            </summary>

            <ul className="mt-4 grid grid-cols-1 gap-x-8 gap-y-3 md:grid-cols-2">
              {catalog.syncRequirements.map((req) => (
                <li
                  key={req.id}
                  className="text-base leading-relaxed text-text"
                >
                  <strong className="font-semibold">{req.label}:</strong>{" "}
                  {req.detail}
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </section>
  );
}
