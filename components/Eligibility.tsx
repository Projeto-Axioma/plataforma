import Link from "next/link";
import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import { getFallbackPublicEdition, type PublicEditionView } from "@/lib/edition";

const ELIGIBILITY_ITEMS = [
  "Estudantes do 9º ano do Ensino Fundamental ao 3º ano do Ensino Médio.",
  "Alunos matriculados em escolas públicas ou privadas.",
  "Interesse e curiosidade por matemática, lógica e ciências exatas.",
  "Disponibilidade para participar presencialmente aos sábados no Rio de Janeiro.",
];

export default function Eligibility({
  edition = getFallbackPublicEdition(),
}: {
  edition?: PublicEditionView;
}) {
  return (
    <section id="para-quem" className="px-4 py-14 sm:px-6 lg:px-12 lg:py-20">
      <div className="mx-auto grid max-w-pagina grid-cols-1 items-start gap-12 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-7">
          <Friso variante={1} />
          <h2 className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
            Quem pode participar do Axioma
          </h2>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
            O programa é voltado a jovens com curiosidade intelectual em
            ciências exatas que buscam aprofundamento além do currículo escolar
            e desejam experimentar a dinâmica acadêmica universitária.
          </p>

          <ul className="mt-8 space-y-4">
            {ELIGIBILITY_ITEMS.map((item) => (
              <li key={item} className="group flex items-start gap-3.5">
                <Peca
                  forma="quarto"
                  className="peca-gira mt-1.5 h-4 w-4 shrink-0 text-primary"
                />
                <span className="text-[1.0625rem] leading-relaxed text-text">
                  {item}
                </span>
              </li>
            ))}
          </ul>

          <div className="mt-9 flex flex-wrap items-center gap-4">
            {edition.registrationOpen && (
              <Link href="/cadastro" className="botao botao-principal">
                Fazer inscrição
              </Link>
            )}
            <Link href="/selecao" className="botao botao-contorno">
              Ver as etapas da seleção
            </Link>
          </div>
        </div>

        <div className="lg:col-span-5">
          <div className="painel-escuro p-8 sm:p-10">
            <p className="font-display text-base font-medium text-alternative">
              {edition.editionLabel}. {edition.registrationBadge}.
            </p>
            <h3 className="mt-4 font-display text-3xl font-semibold leading-tight text-white">
              {edition.vacanciesSummary}
            </h3>
            <p className="mt-4 text-base leading-relaxed text-white">
              {edition.vacanciesDetail}
            </p>
            <p className="mt-6 border-t border-white/25 pt-5 text-base text-alternative">
              {edition.scheduleSummary}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
