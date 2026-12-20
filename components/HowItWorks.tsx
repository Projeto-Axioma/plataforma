import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import { EDITION_CONFIG } from "@/config/edition";

const ITEMS = [
  {
    title: "Aos sábados",
    description: `As aulas acontecem semanalmente aos sábados. Cada ciclo dura um semestre letivo. ${EDITION_CONFIG.scheduleSummary}.`,
    fundo: "text-secondary",
    numero: "text-white",
  },
  {
    title: "No IMPA Tech",
    description: `Atividades presenciais no Porto Maravalley (${EDITION_CONFIG.location.street}), integrando estudantes, do 8º ano do fundamental ao 3º ano do médio, ao ambiente universitário no Rio de Janeiro.`,
    fundo: "text-computacao",
    numero: "text-text",
  },
  {
    title: "Gratuito",
    description:
      "Participação 100% gratuita para todos os estudantes selecionados. O transporte até o campus é por conta de cada participante.",
    fundo: "text-dados",
    numero: "text-text",
  },
  {
    title: "Conteúdo universitário",
    description:
      "As turmas partem de minicursos introdutórios independentes e avançam para cursos longos estruturados com foco em rigor e demonstrações.",
    fundo: "text-fisica",
    numero: "text-white",
  },
];

export default function HowItWorks() {
  return (
    <section id="como-funciona" className="px-4 py-14 sm:px-6 lg:px-12 lg:py-20">
      <div className="mx-auto max-w-pagina">
        <Friso variante={0} />
        <h2 className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
          Como funciona
        </h2>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
          Cada encontro equilibra exposição teórica, resolução guiada de
          problemas e acompanhamento próximo dos monitores da graduação.
        </p>

        <ol className="mt-12 grid grid-cols-1 gap-x-8 gap-y-12 sm:grid-cols-2 lg:grid-cols-4">
          {ITEMS.map((item, index) => (
            <li key={item.title} className="group">
              {/* Arco: a peça do "m" do logo carrega o número. */}
              <div className="arco-sobe relative h-[4.6rem] w-[3.7rem]">
                <Peca
                  forma="arco"
                  className={`absolute inset-0 h-full w-full ${item.fundo}`}
                />
                <span
                  className={`absolute inset-x-0 bottom-2.5 text-center font-display text-3xl font-bold leading-none ${item.numero}`}
                >
                  {index + 1}
                </span>
              </div>
              <h3 className="mt-5 font-display text-2xl font-semibold leading-tight text-text">
                {item.title}
              </h3>
              <p className="mt-3 text-[1.0625rem] leading-relaxed text-text">
                {item.description}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
