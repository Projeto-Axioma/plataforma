import Link from "next/link";
import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import type { PublicEditionView } from "@/lib/edition";

const PARTICIPANTES = [
  "Você está entre o 8º ano do ensino fundamental e o 3º ano do ensino médio, em escola pública ou particular.",
  "Gosta de matemática e quer conhecer temas que vão além do currículo escolar.",
  "Pode participar das aulas presenciais aos sábados no Rio de Janeiro.",
];

export default function Eligibility({ edition }: { edition: PublicEditionView }) {
  return (
    <section id="para-quem" className="px-4 py-12 sm:px-6 lg:px-12 lg:py-16">
      <div className="mx-auto grid max-w-pagina gap-8 lg:grid-cols-[1.2fr_1fr] lg:items-center lg:gap-16">
        <div>
          <Friso variante={1} />
          <h2 className="mt-5 font-display text-4xl font-semibold tracking-tight sm:text-5xl">
            Quem pode participar
          </h2>
          <ul className="mt-6 max-w-[58ch] space-y-3">
            {PARTICIPANTES.map((item) => (
              <li key={item} className="group flex items-start gap-3">
                <Peca
                  forma="quarto"
                  className="peca-gira mt-1.5 size-4 shrink-0 text-primary"
                />
                <span className="text-lg leading-normal">{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="painel-escuro p-6 sm:p-9">
          <h3 className="font-display text-3xl font-semibold leading-tight">
            {edition.registrationBadge}
          </h3>
          <p className="mt-4 text-[1.0625rem] leading-normal">
            {edition.vacanciesDetail}
          </p>
          <p className="mt-4 text-base text-alternative">{edition.scheduleSummary}</p>
          <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-2">
            {edition.registrationOpen && (
              <Link href="/cadastro" className="botao botao-claro">
                Fazer inscrição
              </Link>
            )}
            <Link
              href="/selecao"
              className={edition.registrationOpen
                ? "inline-flex min-h-11 items-center font-display text-[1.0625rem] font-medium underline decoration-2 underline-offset-4 hover:text-alternative"
                : "botao botao-claro"}
            >
              Ver etapas da seleção
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
