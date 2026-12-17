import Link from "next/link";
import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import { EDITION_CONFIG } from "@/config/edition";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";

export default function About() {
  return (
    <section
      id="sobre"
      className="border-b border-secondary/15 bg-background px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-7">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            01 / O projeto
          </p>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            O que é o Projeto Axioma?
          </h2>

          <p className="mt-6 text-base leading-relaxed text-text/85 sm:text-lg">
            O Projeto Axioma tem como objetivo despertar o interesse pelas
            ciências exatas, identificando e apoiando jovens talentosos do Rio
            de Janeiro. O programa prepara e introduz estudantes a conteúdos de
            matemática normalmente explorados apenas na universidade.
          </p>

          <p className="mt-4 text-base leading-relaxed text-text/85 sm:text-lg">
            As aulas são ministradas por graduandos do curso de Bacharelado em
            Matemática para Tecnologia e Inovação do IMPA Tech, sob orientação
            da{" "}
            <strong className="font-semibold text-secondary">
              {EDITION_CONFIG.coordination.orientation}
            </strong>{" "}
            e consultoria científica e pedagógica do professor e pesquisador do
            IMPA{" "}
            <strong className="font-semibold text-secondary">
              {EDITION_CONFIG.coordination.scientificConsultancy}
            </strong>
            .
          </p>

          <blockquote className="mt-8 rounded-2xl border border-secondary/15 border-l-4 border-l-primary bg-surface p-6 shadow-sm">
            <p className="text-base italic leading-relaxed text-text/90">
              “Um axioma é uma proposição cuja verdade é tão evidente que nenhum
              raciocínio pode torná-la mais clara — a base de um sistema dedutivo
              formal. Com os alunos do projeto, consolidamos conhecimentos para
              que se tornem cada vez mais interessados nessa bela e importante
              ciência.”
            </p>
            <p className="mt-3 font-display text-sm font-bold text-secondary">
              — Equipe Axioma, IMPA Tech
            </p>
          </blockquote>

          <div className="mt-7 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-secondary/15 bg-surface px-5 py-4">
            <p className="text-sm text-text/80">
              Quer saber quem coordena, ministra as aulas e organiza o projeto?
            </p>
            <Link
              href="/equipe"
              className="inline-flex shrink-0 items-center gap-2 font-display text-sm font-semibold text-secondary underline decoration-primary decoration-2 underline-offset-4 transition-colors hover:text-primary"
            >
              Conheça a equipe
              <span aria-hidden="true">→</span>
            </Link>
          </div>
        </div>

        <div className="lg:col-span-5">
          <EditorialMediaFrame
            slot={MEDIA_SLOTS_BY_ID.about}
            aspectClass="aspect-[4/3] lg:aspect-[5/6]"
            sizes="(max-width: 1024px) 100vw, 40vw"
          />
        </div>
      </div>
    </section>
  );
}
