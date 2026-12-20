import CourseCalendar from "@/components/CourseCalendar";
import CourseFigure from "@/components/CourseFigure";
import Friso from "@/components/Friso";
import IndicadorAbstracao from "@/components/IndicadorAbstracao";
import FormatosDeAula from "@/components/FormatosDeAula";
import { MINICOURSE_PERIODS } from "@/data/schedule";
import {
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

export default function CourseCatalog({ catalog }: CourseCatalogProps) {
  const porSlug: Record<string, CourseItem> = Object.fromEntries(
    catalog.courses.map((course) => [course.slug, course]),
  );
  const extensivos = catalog.courses.filter(
    (course) => course.modality === "extensivo",
  );

  return (
    <section
      id="catalogo"
      className="px-4 pb-16 pt-10 sm:px-6 lg:px-12 lg:pb-24 lg:pt-14"
    >
      <div className="mx-auto max-w-pagina">
        <Friso variante={0} />
        <h1 className="mt-6 font-display text-4xl font-semibold leading-[1.06] tracking-tight text-text sm:text-6xl">
          Cursos
        </h1>
        <FormatosDeAula />

        {/* Cursos longos */}
        <h2
          id="cursos-longos"
          className="mt-16 scroll-mt-24 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
          Cursos longos
        </h2>
        <p className="mt-4 max-w-2xl text-lg leading-relaxed text-text">
          Previstos para o Ciclo 2027.1. Os do Ciclo 2027.2 ainda não
          estão definidos.
        </p>
        <div className="mt-9 grid grid-cols-1 gap-x-8 gap-y-12 md:grid-cols-3">
          {extensivos.map((course) => (
            <article key={course.slug}>
              <div className="flex aspect-[4/3] items-center justify-center rounded-tr-[3.5rem] bg-background">
                <CourseFigure slug={course.slug} className="h-[76%] w-auto" />
              </div>
              <p className="rotulo mt-5">{course.area}</p>
              <h3 className="mt-2 font-display text-3xl font-semibold leading-tight text-text">
                {course.title}
              </h3>
              <p className="mt-2.5 text-[1.0625rem] leading-relaxed text-text">
                {course.summary}
              </p>
              <div className="mt-2">
                <IndicadorAbstracao
                  nota={course.abstraction}
                  explicacao={course.abstractionNote}
                />
              </div>
            </article>
          ))}
        </div>

        {/* Minicursos, na ordem em que estão previstos */}
        <h2
          id="minicursos"
          className="mt-20 scroll-mt-24 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
          Minicursos
        </h2>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
          Um depois do outro, na ordem abaixo. Cada ciclo tem temas
          próprios: Probabilidade e Estatística, por exemplo, só entram no
          Ciclo 2027.2. O Ciclo 2027.2 continua o 2027.1, mas não depende dele.
        </p>

        {MINICOURSE_PERIODS.map((period) => (
          <div
            key={period.id}
            id={`semestre-${period.id}`}
            className="mt-14 scroll-mt-24 border-t-2 border-secondary pt-7"
          >
            <h3 className="font-display text-3xl font-semibold leading-tight text-text sm:text-4xl">
              {period.title}
            </h3>
            <p className="mt-2 text-lg text-text">
              De {period.monthsLabel}.{" "}
              {aberturaETestes(period)}
              {period.note ? ` ${period.note}` : ""}
            </p>

            <div className="mt-8">
              <CourseCalendar period={period} courses={porSlug} />
            </div>

            <ol className="mt-10 grid grid-cols-1 gap-x-10 gap-y-9 md:grid-cols-2">
              {minicoursesInOrder(period).map((slug) => {
                const course = porSlug[slug];
                if (!course) return null;
                return (
                  <li key={slug} className="flex items-start gap-5 sm:gap-6">
                    <div className="flex h-28 w-28 shrink-0 items-center justify-center rounded-tr-[2rem] bg-background sm:h-36 sm:w-44">
                      <CourseFigure slug={slug} className="h-[78%] w-auto" />
                    </div>
                    <div className="min-w-0">
                      <h4 className="font-display text-2xl font-semibold leading-tight text-text max-sm:[overflow-wrap:break-word]">
                        {course.title}
                      </h4>
                      <p className="mt-1 font-display text-base font-medium text-secondary">
                        {datesOf(period, slug)}
                      </p>
                      <p className="mt-2 text-[1.0625rem] leading-relaxed text-text">
                        {course.summary}
                      </p>
                      <div className="mt-3">
                        <IndicadorAbstracao
                          nota={course.abstraction}
                          explicacao={course.abstractionNote}
                        />
                      </div>
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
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
              <span className="link-texto">Ver requisitos de sincronização</span>
            </summary>

            <ul className="mt-4 grid grid-cols-1 gap-x-8 gap-y-3 md:grid-cols-2">
              {catalog.syncRequirements.map((req) => (
                <li key={req.id} className="text-base leading-relaxed text-text">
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
