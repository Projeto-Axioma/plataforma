import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import { EDITION_CONFIG } from "@/config/edition";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";

const HERO_FACTS = [
  { label: "Acesso", value: "100% gratuito" },
  { label: "Formato", value: "Presencial no IMPA Tech" },
  { label: "Frequência", value: "Aos sábados" },
  { label: "Condução", value: "Mentoria universitária" },
];

export default function Hero() {
  return (
    <section
      id="inicio"
      className="relative overflow-hidden border-b border-secondary/15 bg-background px-4 pb-16 pt-12 sm:px-6 lg:pb-24 lg:pt-16"
    >
      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-7">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Extensão do IMPA Tech · {EDITION_CONFIG.registrationBadge}
          </p>

          <h1 className="mt-4 max-w-2xl font-display text-4xl font-bold leading-[1.08] tracking-tight text-secondary sm:text-5xl lg:text-[3.25rem]">
            Matemática universitária para estudantes do ensino médio
          </h1>

          <p className="mt-6 max-w-xl text-base leading-relaxed text-text/80 sm:text-lg">
            O Projeto Axioma oferece aulas gratuitas e presenciais no Rio de
            Janeiro para jovens com interesse em ciências exatas, aproximando o
            raciocínio formal da graduação desde os primeiros anos de formação.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3.5">
            <a
              href="#catalogo"
              className="inline-flex items-center justify-center rounded-lg bg-secondary px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-primary sm:text-base"
            >
              Explorar catálogo
            </a>
            <a
              href="#selecao"
              className="inline-flex items-center justify-center rounded-lg border border-secondary/25 bg-surface px-6 py-3 text-sm font-semibold text-secondary transition-colors hover:border-primary hover:bg-white sm:text-base"
            >
              Como participar
            </a>
          </div>

          <dl className="mt-10 grid grid-cols-2 gap-4 border-t border-secondary/15 pt-6 sm:grid-cols-4">
            {HERO_FACTS.map((fact) => (
              <div key={fact.label} className="min-w-0">
                <dt className="font-mono text-[11px] uppercase tracking-wider text-secondary/70">
                  {fact.label}
                </dt>
                <dd className="mt-1 font-display text-sm font-semibold text-secondary">
                  {fact.value}
                </dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="relative mx-auto w-full max-w-md lg:col-span-5 lg:max-w-none">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -bottom-5 -right-5 hidden h-28 w-28 rounded-tl-full bg-alternative/75 sm:block"
          />
          <div className="relative">
            <EditorialMediaFrame
              slot={MEDIA_SLOTS_BY_ID.hero}
              aspectClass="aspect-[3/4]"
              sizes="(max-width: 1024px) 100vw, 40vw"
              priority
              compact
            />
          </div>
        </div>
      </div>
    </section>
  );
}
