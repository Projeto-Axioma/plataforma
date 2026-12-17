import { EDITION_CONFIG } from "@/config/edition";

const ITEMS = [
  {
    number: "01",
    title: "Aos sábados",
    description: `As aulas acontecem semanalmente aos sábados durante o semestre letivo. ${EDITION_CONFIG.scheduleSummary}.`,
  },
  {
    number: "02",
    title: "No IMPA Tech",
    description: `Atividades presenciais no Porto Maravalley (${EDITION_CONFIG.location.street}), integrando estudantes do ensino médio ao ambiente universitário no Rio de Janeiro.`,
  },
  {
    number: "03",
    title: "Aulas gratuitas",
    description:
      "Participação integralmente gratuita para todos os alunos selecionados. O transporte até o campus fica sob responsabilidade individual.",
  },
  {
    number: "04",
    title: "Conteúdo universitário",
    description:
      "As turmas partem de minicursos introdutórios independentes e avançam para cursos extensivos estruturados com foco em rigor e demonstrações.",
  },
];

export default function HowItWorks() {
  return (
    <section
      id="como-funciona"
      className="border-b border-secondary/15 bg-surface px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mx-auto max-w-6xl">
        <div className="max-w-2xl">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            02 / Como funciona
          </p>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Rotina presencial, ritmo universitário
          </h2>
          <p className="mt-4 text-base leading-relaxed text-text/80">
            Cada encontro equilibra exposição teórica, resolução guiada de
            problemas e acompanhamento próximo dos monitores da graduação.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-2">
          {ITEMS.map((item) => (
            <article
              key={item.number}
              className="rounded-2xl border border-secondary/15 bg-background p-6 sm:p-7"
            >
              <span className="font-mono text-xs font-medium text-primary">
                {item.number}
              </span>
              <h3 className="mt-3 font-display text-xl font-bold text-secondary">
                {item.title}
              </h3>
              <p className="mt-2.5 text-base leading-relaxed text-text/80">
                {item.description}
              </p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
