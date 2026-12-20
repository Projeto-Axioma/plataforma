import Peca from "@/components/Peca";
import { courseAnchor, timetableOf } from "@/lib/schedule";
import type { CourseArea, CourseItem, MinicoursePeriod } from "@/types";

const CORES: Record<CourseArea, { bloco: string; peca: string }> = {
  Fundamentos: { bloco: "bg-fisica text-white", peca: "text-fisica" },
  "Álgebra e Números": {
    bloco: "bg-secondary text-white",
    peca: "text-secondary",
  },
  "Combinatória e Probabilidade": {
    bloco: "bg-dados text-text",
    peca: "text-dados",
  },
  Geometria: { bloco: "bg-computacao text-text", peca: "text-computacao" },
  "Análise e Cálculo": { bloco: "bg-primary text-text", peca: "text-primary" },
};

const diaEMes = new Intl.DateTimeFormat("pt-BR", {
  day: "2-digit",
  month: "2-digit",
  timeZone: "UTC",
});

interface CourseCalendarProps {
  period: MinicoursePeriod;
  courses: Record<string, CourseItem>;
}

export default function CourseCalendar({
  period,
  courses,
}: CourseCalendarProps) {
  const dias = timetableOf(period);
  const areas = new Set(
    period.blocks
      .map((b) => (b.slug ? courses[b.slug]?.area : undefined))
      .filter((area): area is CourseArea => Boolean(area)),
  );

  return (
    <details className="mt-5 border-t border-secondary/30 open:pb-5">
      <summary className="cursor-pointer py-4 font-display text-lg font-medium text-secondary underline-offset-4 hover:underline">
        Calendário por sábado
        <span className="sr-only"> do {period.title}</span>
      </summary>

      <ul
        aria-label="Áreas dos minicursos"
        className="mb-4 flex flex-wrap gap-x-6 gap-y-2"
      >
        {[...areas].map((area) => (
          <li key={area} className="flex items-center gap-2">
            <Peca forma="quarto" className={`size-4 ${CORES[area].peca}`} />
            {area}
          </li>
        ))}
      </ul>

      <table className="w-full table-fixed border-separate border-spacing-1 text-left">
        <caption className="sr-only">
          Horários do {period.title}. Os nomes levam à descrição de cada
          minicurso.
        </caption>
        <thead className="sticky top-[4.25rem] z-10 bg-surface font-display text-base sm:top-[4.75rem]">
          <tr>
            <th scope="col" className="w-14 py-2 sm:w-28">
              Sábado
            </th>
            <th scope="col" className="px-2">
              1º horário
            </th>
            <th scope="col" className="px-2">
              2º horário
            </th>
          </tr>
        </thead>
        <tbody>
          {dias.map(({ iso, date, slots }) => (
            <tr key={iso}>
              <th
                scope="row"
                className="h-11 border-t border-secondary/25 font-mono text-base font-medium"
              >
                <time dateTime={iso}>{diaEMes.format(date)}</time>
              </th>
              {slots.map((slot, index) => {
                if (!slot) return null;
                const { block, span } = slot;
                const curso = block?.slug ? courses[block.slug] : undefined;
                if (!curso) {
                  const cor =
                    block?.kind === "avaliacao"
                      ? "bg-text text-surface"
                      : "bg-alternative text-text";
                  return (
                    <td
                      key={index}
                      rowSpan={span}
                      className={`rounded-tr-xl px-2 py-2 font-display font-medium sm:px-4 ${block ? cor : ""}`}
                    >
                      {block?.label ?? (
                        <span className="sr-only">Sem atividade prevista</span>
                      )}
                    </td>
                  );
                }
                return (
                  <td
                    key={index}
                    rowSpan={span}
                    className={`relative rounded-tr-xl font-display font-medium ${CORES[curso.area].bloco}`}
                  >
                    <a
                      href={`#${courseAnchor(curso.slug, period)}`}
                      className="static flex min-h-11 scroll-mt-10 items-center hyphens-auto px-2 py-2 leading-tight underline underline-offset-4 [overflow-wrap:anywhere] before:absolute before:inset-0 hover:decoration-2 sm:px-4 sm:text-lg"
                    >
                      {curso.title}
                      <span className="sr-only">, {curso.area}</span>
                    </a>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
