import Peca from "@/components/Peca";
import { MINICOURSE_PERIODS } from "@/data/schedule";

/**
 * Explicação visual de como funciona um sábado em cada formato de curso.
 * Só mostra durações e estrutura; os horários de início e fim não entram aqui.
 */
export default function FormatosDeAula() {
  return (
    <div className="mt-10">
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {/* Extensivos: aula + monitoria opcional, mesmo tamanho */}
        <section
          aria-labelledby="formato-extensivo"
          className="painel flex flex-col p-5 sm:p-6"
        >
          <h3
            id="formato-extensivo"
            className="flex items-center gap-2.5 font-display text-2xl font-semibold text-text"
          >
            <a href="#cursos-longos" className="group flex items-center gap-2.5 underline-offset-4 hover:underline">
              <Peca forma="quarto" className="peca-gira h-4 w-4 shrink-0 text-secondary" />
              Cursos longos
            </a>
          </h3>
          <p className="mt-2 text-[1.0625rem] leading-relaxed text-text">
            Duram um semestre. Todo sábado, aula e monitoria opcional. Os do 2º semestre de 2027 ainda não estão definidos.
          </p>
          <ul
            className="mt-5 flex flex-1 gap-1.5"
            aria-label="Um sábado de curso longo, em duas partes de mesma duração"
          >
            <li
              className="flex min-h-24 flex-1 flex-col justify-between border-2 border-secondary bg-secondary p-3 text-white"
              style={{ borderTopRightRadius: "1.25rem" }}
            >
              <span className="font-display text-xl font-semibold">Aula</span>
              <span className="text-base">1h45</span>
            </li>
            <li
              className="flex min-h-24 flex-1 flex-col justify-between border-2 border-dashed border-secondary bg-transparent p-3 text-text"
              style={{ borderTopRightRadius: "1.25rem" }}
            >
              <span className="font-display text-xl font-semibold">
                Monitoria
              </span>
              <span className="text-base">1h45, opcional</span>
            </li>
          </ul>
        </section>

        {/* Minicursos: duas aulas por sábado, monitoria só de vez em quando */}
        <section
          aria-labelledby="formato-minicurso"
          className="painel flex flex-col p-5 sm:p-6"
        >
          <h3
            id="formato-minicurso"
            className="flex items-center gap-2.5 font-display text-2xl font-semibold text-text"
          >
            <a href="#minicursos" className="group flex items-center gap-2.5 underline-offset-4 hover:underline">
              <Peca
                forma="semicirculo"
                className="h-2.5 w-5 shrink-0 text-secondary"
              />
              Minicursos
            </a>
          </h3>
          <p className="mt-2 text-[1.0625rem] leading-relaxed text-text">
            Cada um dura um semestre e foi pensado para dois semestres
            seguidos, mas dá para fazer só um. Dois horários de aula por
            sábado, monitoria às vezes.
          </p>
          <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[1.0625rem]">
            {MINICOURSE_PERIODS.map((period) => (
              <a
                key={period.id}
                href={`#semestre-${period.id}`}
                className="link-texto"
              >
                {period.title}
              </a>
            ))}
          </p>
          <div
            role="group"
            aria-label="Um sábado de minicursos, com dois horários de aula e monitoria ocasional"
            className="mt-auto pt-5"
          >
            <ul className="flex gap-1.5">
              <li
                className="flex min-h-24 flex-1 flex-col justify-between border-2 border-secondary bg-secondary p-3 text-white"
                style={{ borderTopRightRadius: "1.25rem" }}
              >
                <span className="font-display text-xl font-semibold">Aula</span>
                <span className="text-base">1º horário</span>
              </li>
              <li
                className="flex min-h-24 flex-1 flex-col justify-between border-2 border-primary bg-primary p-3 text-text"
                style={{ borderTopRightRadius: "1.25rem" }}
              >
                <span className="font-display text-xl font-semibold">Aula</span>
                <span className="text-base">2º horário</span>
              </li>
            </ul>
            <p
              className="mt-1.5 border-2 border-dashed border-secondary px-3 py-2 text-base text-text"
              style={{ borderTopRightRadius: "1.25rem" }}
            >
              <span className="font-display font-semibold">Monitoria</span>{" "}
              ocasional, nos sábados em que houver
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
