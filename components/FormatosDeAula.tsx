import Peca from "@/components/Peca";
import { MINICOURSE_PERIODS } from "@/data/schedule";

const HORARIO = {
  aula: "border-secondary bg-secondary text-white",
  segundo: "border-primary bg-primary text-text",
  monitoria: "border-dashed border-secondary text-text",
};

function Horario({
  titulo,
  detalhe,
  tipo,
}: {
  titulo: string;
  detalhe: string;
  tipo: keyof typeof HORARIO;
}) {
  return (
    <li
      className={`flex min-h-22 min-w-0 flex-1 flex-col justify-between rounded-tr-2xl border-2 p-3 ${HORARIO[tipo]}`}
    >
      <span className="font-display text-lg font-semibold sm:text-xl">
        {titulo}
      </span>
      <span>{detalhe}</span>
    </li>
  );
}

export default function FormatosDeAula() {
  return (
    <section aria-labelledby="formatos" className="mt-7">
      <h2 id="formatos" className="sr-only">
        Como funcionam as aulas aos sábados
      </h2>
      <div className="grid gap-6 md:grid-cols-2 lg:gap-10">
        <div className="flex flex-col">
          <h3 className="font-display text-2xl font-semibold">
            <a
              href="#cursos-longos"
              className="group inline-flex min-h-11 items-center gap-3 underline decoration-2 underline-offset-4 hover:text-secondary"
            >
              <Peca
                forma="quarto"
                className="peca-gira size-4 text-secondary"
              />
              Cursos longos
            </a>
          </h3>
          <p className="mt-1 max-w-[54ch] text-[1.0625rem] leading-normal">
            Você estuda um tema durante todo o semestre. A cada sábado, tem uma
            aula e uma monitoria opcional.
          </p>
          <ul className="mt-4 flex gap-2" aria-label="Um sábado de curso longo">
            <Horario tipo="aula" titulo="Aula" detalhe="1h45" />
            <Horario
              tipo="monitoria"
              titulo="Monitoria"
              detalhe="1h45, opcional"
            />
          </ul>
        </div>

        <div>
          <h3 className="font-display text-2xl font-semibold">
            <a
              href="#minicursos"
              className="group inline-flex min-h-11 items-center gap-3 underline decoration-2 underline-offset-4 hover:text-secondary"
            >
              <Peca forma="semicirculo" className="h-3 w-6 text-secondary" />
              Minicursos
            </a>
          </h3>
          <p className="mt-1 max-w-[54ch] text-[1.0625rem] leading-normal">
            Você explora vários temas em sequência. São duas aulas por sábado,
            com monitoria em alguns encontros.
          </p>
          <ul className="mt-4 flex gap-2" aria-label="Um sábado de minicursos">
            <Horario tipo="aula" titulo="Aula" detalhe="1º horário" />
            <Horario tipo="segundo" titulo="Aula" detalhe="2º horário" />
          </ul>
          <div className="mt-2 flex flex-wrap gap-x-6">
            {MINICOURSE_PERIODS.map((period) => (
              <a
                key={period.id}
                href={`#semestre-${period.id}`}
                className="link-texto inline-flex min-h-11 items-center text-[1.0625rem]"
              >
                {period.title}
              </a>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
