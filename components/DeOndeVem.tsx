import Friso from "@/components/Friso";
import BaseDoMapa from "@/components/mapa/BaseDoMapa";
import MapaDosAlunos from "@/components/mapa/MapaDosAlunos";
import { lugaresPorExtenso } from "@/lib/mapa";
import { getStudentOrigins } from "@/lib/student-origins";

/** Só existe na página depois que um ADM registra o início das aulas do ciclo. */
export default async function DeOndeVem() {
  const origens = await getStudentOrigins();
  if (!origens) return null;

  const {
    edition_code: ciclo,
    rio_neighborhoods: bairros,
    other_municipalities: municipios,
    average_km: distancia,
  } = origens;

  return (
    <section
      id="de-onde-vem"
      aria-labelledby="titulo-de-onde-vem"
      className="px-4 pb-14 pt-2 sm:px-6 lg:px-12 lg:pb-20"
    >
      <div className="mx-auto max-w-pagina">
        <Friso variante={3} />
        <h2
          id="titulo-de-onde-vem"
          className="mt-5 font-display text-4xl font-semibold tracking-tight sm:text-5xl"
        >
          De onde vêm os alunos
        </h2>
        <p className="mt-4 mb-8 max-w-[62ch] text-lg leading-normal lg:mb-10">
          Os alunos do Ciclo {ciclo} vêm de{" "}
          {lugaresPorExtenso(bairros, municipios)}. Em média, moram a{" "}
          {distancia} km do IMPA Tech, em linha reta.
        </p>
        <MapaDosAlunos origens={origens}>
          <BaseDoMapa />
        </MapaDosAlunos>
      </div>
    </section>
  );
}
