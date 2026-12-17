import { EDITION_CONFIG } from "@/config/edition";

const ELIGIBILITY_ITEMS = [
  "Estudantes do 9º ano do Ensino Fundamental ao 3º ano do Ensino Médio.",
  "Alunos matriculados em escolas públicas ou privadas.",
  "Interesse e curiosidade por matemática, lógica e ciências exatas.",
  "Disponibilidade para participar presencialmente aos sábados no Rio de Janeiro.",
];

export default function Eligibility() {
  return (
    <section
      id="para-quem"
      className="border-b border-secondary/15 bg-background px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-6">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            03 / Para quem é
          </p>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Quem pode participar do Axioma
          </h2>
          <p className="mt-4 text-base leading-relaxed text-text/80 sm:text-lg">
            O programa é voltado a jovens com curiosidade intelectual em
            ciências exatas que buscam aprofundamento além do currículo escolar
            e desejam experimentar a dinâmica acadêmica universitária.
          </p>

          <ul className="mt-7 space-y-3.5 border-t border-secondary/15 pt-6">
            {ELIGIBILITY_ITEMS.map((item) => (
              <li key={item} className="flex items-start gap-3">
                <span
                  aria-hidden="true"
                  className="mt-1 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-computacao text-xs font-bold text-white"
                >
                  ✓
                </span>
                <span className="text-sm leading-relaxed text-text/85 sm:text-base">
                  {item}
                </span>
              </li>
            ))}
          </ul>
        </div>

        <div className="lg:col-span-6">
          <div className="rounded-2xl bg-secondary p-7 text-white shadow-sm sm:p-9">
            <p className="font-mono text-xs uppercase tracking-widest text-alternative">
              {EDITION_CONFIG.editionLabel} · {EDITION_CONFIG.registrationBadge}
            </p>
            <h3 className="mt-4 font-display text-2xl font-bold text-white sm:text-3xl">
              {EDITION_CONFIG.vacanciesSummary}
            </h3>
            <p className="mt-3 text-sm leading-relaxed text-white/85 sm:text-base">
              {EDITION_CONFIG.vacanciesDetail}
            </p>
            <p className="mt-6 border-t border-white/15 pt-4 font-mono text-xs text-alternative">
              {EDITION_CONFIG.scheduleSummary}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
