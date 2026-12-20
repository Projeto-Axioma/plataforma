import Link from "next/link";
import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import Friso from "@/components/Friso";
import { EDITION_CONFIG } from "@/config/edition";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";

export default function About() {
  return (
    <section id="sobre" className="px-4 pb-16 pt-10 sm:px-6 lg:px-12 lg:pb-24 lg:pt-14">
      <div className="mx-auto grid max-w-pagina grid-cols-1 items-start gap-12 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-7">
          <Friso variante={2} />
          <h1 className="mt-6 font-display text-4xl font-semibold leading-[1.06] tracking-tight text-text sm:text-6xl">
            O que é o Projeto Axioma?
          </h1>

          <p className="mt-6 text-lg leading-relaxed text-text">
            O Projeto Axioma tem como objetivo despertar o interesse pelas
            ciências exatas, identificando e apoiando jovens talentosos do Rio
            de Janeiro. O programa prepara e introduz estudantes a conteúdos de
            matemática normalmente explorados apenas na universidade.
          </p>

          <p className="mt-4 text-lg leading-relaxed text-text">
            As aulas são ministradas por graduandos do curso de Bacharelado em
            Matemática para Tecnologia e Inovação do IMPA Tech, sob orientação
            da{" "}
            <strong className="font-semibold">
              {EDITION_CONFIG.coordination.orientation}
            </strong>{" "}
            e consultoria científica e pedagógica do professor e pesquisador do
            IMPA{" "}
            <strong className="font-semibold">
              {EDITION_CONFIG.coordination.scientificConsultancy}
            </strong>
            .
          </p>

          <blockquote className="mt-10 border-t-2 border-secondary pt-6">
            <p className="font-display text-2xl font-medium leading-snug text-text">
              “Um axioma é uma proposição cuja verdade é tão evidente que nenhum
              raciocínio pode torná-la mais clara: a base de um sistema dedutivo
              formal. Com os alunos do projeto, consolidamos conhecimentos para
              que se tornem cada vez mais interessados nessa bela e importante
              ciência.”
            </p>
            <footer className="mt-4 text-base text-text">
              Equipe Axioma, IMPA Tech
            </footer>
          </blockquote>

          <p className="mt-8 text-[1.0625rem] leading-relaxed text-text">
            Quer saber como tudo começou?{" "}
            <Link href="#nossa-historia" className="link-texto">
              Leia a nossa história
            </Link>
            . E, para saber quem coordena, ministra as aulas e organiza o
            projeto,{" "}
            <Link href="/equipe" className="link-texto">
              conheça a equipe
            </Link>
            .
          </p>
        </div>

        <div className="lg:col-span-5 lg:pt-16">
          <EditorialMediaFrame
            slot={MEDIA_SLOTS_BY_ID.about}
            aspectClass="aspect-[3/2]"
            sizes="(max-width: 1024px) 100vw, 42vw"
          />
        </div>
      </div>
    </section>
  );
}
