import Peca from "@/components/Peca";
import {
  allSaturdaysOf,
  monthsOf,
  saturdayIndex,
  saturdaysOf,
} from "@/lib/schedule";
import type { CourseArea, CourseItem, MinicoursePeriod } from "@/types";

/** Cor de cada área no calendário. O texto escolhido passa em contraste sobre a cor. */
/** Abertura e testes têm cor própria, fora das cores das áreas. */
const COR_ABERTURA = "bg-alternative text-text";
const COR_TESTE = "bg-text text-background";

const COR_DA_AREA: Record<CourseArea, { bloco: string; peca: string }> = {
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

interface CourseCalendarProps {
  period: MinicoursePeriod;
  courses: Record<string, CourseItem>;
}

/**
 * Linha do tempo de um semestre: uma coluna por sábado com aula ou teste, duas linhas porque há
 * duas aulas por sábado. Só aparece em telas largas; no celular as mesmas
 * datas estão escritas na lista de minicursos.
 */
export default function CourseCalendar({ period, courses }: CourseCalendarProps) {
  // O cabeçalho mostra todos os sábados do semestre. As aulas ocupam só os
  // sábados com aula; quando há sábados sem aula (2º semestre), os blocos são
  // esticados para preencher a largura toda e ficam um pouco fora de sincronia
  // com as datas de cima, de propósito: ainda não se sabe quais sábados serão.
  const todos = allSaturdaysOf(period);
  const colunasDeAula = saturdaysOf(period).length;
  const meses = monthsOf(period);
  const areas = [
    ...new Set(
      period.blocks
        .map((bloco) => (bloco.slug ? courses[bloco.slug]?.area : undefined))
        .filter((area): area is CourseArea => Boolean(area)),
    ),
  ];

  return (
    <div className="hidden lg:block">
      <div
        role="img"
        aria-label={`Calendário do ${period.title}, em linha do tempo. As datas de cada minicurso estão na lista abaixo.`}
      >
        <div
          className="grid gap-x-1"
          style={{
            gridTemplateColumns: `repeat(${todos.length}, minmax(0, 1fr))`,
          }}
        >
          {meses.map((mes) => (
            <div
              key={mes.nome}
              style={{ gridColumn: `span ${mes.sabados}`, gridRow: 1 }}
              className="border-l-2 border-secondary pl-2 font-display text-base font-semibold capitalize text-text"
            >
              {mes.nome}
            </div>
          ))}
          {todos.map((sabado) => (
            <div
              key={sabado.toISOString()}
              style={{ gridRow: 2 }}
              className="pb-1.5 pl-2 font-mono text-sm text-text"
            >
              {sabado.getUTCDate()}
            </div>
          ))}
        </div>

        <div
          className="grid gap-x-1 gap-y-1.5"
          style={{
            gridTemplateColumns: `repeat(${colunasDeAula}, minmax(0, 1fr))`,
          }}
        >
          {period.blocks.map((bloco) => {
            const inicio = saturdayIndex(period, bloco.start);
            // O último bloco de cada linha vai até o fim: a linha nunca termina com vazio.
            const ultimoDaLinha = !period.blocks.some(
              (outro) =>
                outro.row === bloco.row &&
                saturdayIndex(period, outro.start) > inicio,
            );
            const fim = ultimoDaLinha
              ? colunasDeAula - 1
              : saturdayIndex(period, bloco.end);
            const duracao = fim - inicio + 1;
            const curso = bloco.slug ? courses[bloco.slug] : undefined;
            const cor = curso
              ? COR_DA_AREA[curso.area].bloco
              : bloco.kind === "abertura"
                ? COR_ABERTURA
                : COR_TESTE;
            return (
              <div
                key={`${bloco.row}-${bloco.start}`}
                lang="pt-BR"
                style={{
                  gridColumn: `${inicio + 1} / span ${duracao}`,
                  gridRow: bloco.row + 1,
                  borderTopRightRadius: "0.9rem",
                }}
                className={`min-h-[4.75rem] hyphens-auto break-words px-2 py-2 font-display text-[0.8125rem] font-medium leading-[1.15] ${cor}`}
              >
                {curso ? curso.title : bloco.label}
              </div>
            );
          })}
        </div>
      </div>

      <ul className="mt-5 flex flex-wrap gap-x-7 gap-y-2 text-base text-text">
        {areas.map((area) => (
          <li key={area} className="flex items-center gap-2">
            <Peca
              forma="quarto"
              className={`h-4 w-4 shrink-0 ${COR_DA_AREA[area].peca}`}
            />
            {area}
          </li>
        ))}
        <li className="flex items-center gap-2">
          <span
            aria-hidden="true"
            className="h-4 w-4 shrink-0 border border-secondary/40 bg-alternative"
            style={{ borderTopRightRadius: "0.5rem" }}
          />
          Abertura
        </li>
        <li className="flex items-center gap-2">
          <span
            aria-hidden="true"
            className="h-4 w-4 shrink-0 bg-text"
            style={{ borderTopRightRadius: "0.5rem" }}
          />
          Testes
        </li>
      </ul>
    </div>
  );
}
