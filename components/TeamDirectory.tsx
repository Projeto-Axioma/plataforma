"use client";

import Image from "next/image";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import { COURSES_CATALOG } from "@/data/courses";
import { MINICOURSE_PERIODS } from "@/data/schedule";
import { minicoursesInOrder } from "@/lib/schedule";
import type { MediaAccent, TeamGroup, TeamGroupMeta, TeamMember } from "@/types";

const COR_DA_PECA: Record<MediaAccent, string> = {
  primary: "text-primary",
  secondary: "text-secondary",
  computacao: "text-computacao",
  dados: "text-dados",
  fisica: "text-fisica",
};

function membrosDo(grupo: TeamGroup, todos: TeamMember[]): TeamMember[] {
  const membros = todos.filter((member) => member.group === grupo);
  // Ex-membros saem de quem mais participou para quem menos participou.
  return grupo === "ex_membros"
    ? [...membros].sort(
        (a, b) =>
          (b.participation ?? b.periods?.length ?? 0) -
          (a.participation ?? a.periods?.length ?? 0),
      )
    : membros;
}

/** Foto ou, sem foto, as iniciais com uma peça do logo. */
function Retrato({
  member,
  fallbackSrc = null,
  sizes,
  iniciais = "text-6xl",
  semIniciais = false,
}: {
  member: TeamMember;
  fallbackSrc?: string | null;
  sizes: string;
  iniciais?: string;
  semIniciais?: boolean;
}) {
  const fontes = [member.photoSrc, fallbackSrc].filter(
    (url, index, arr): url is string =>
      Boolean(url) && arr.indexOf(url) === index,
  );
  const [tentativa, setTentativa] = useState(0);
  const src = fontes[tentativa] ?? null;
  return src ? (
    <Image
      src={src}
      alt={member.photoAlt}
      fill
      sizes={sizes}
      // As fotos da API já chegam reduzidas e com cache; só as locais passam pelo Next.
      unoptimized={!src.startsWith("/images/")}
      onError={() => setTentativa((atual) => atual + 1)}
      className="foto-aproxima object-cover"
    />
  ) : (
    <div className="relative flex h-full w-full items-end overflow-hidden p-[clamp(0.6rem,8cqh,1.5rem)] [container-type:size]">
      <Peca
        forma="quarto"
        giro={90}
        className={`peca-gira absolute right-0 top-0 h-2/5 w-auto ${COR_DA_PECA[member.accent]}`}
      />
      {!semIniciais && (
      <span
        className={`relative font-display font-semibold leading-none text-text ${iniciais}`}
        style={{ fontSize: "min(42cqh, 22cqw, 3.75rem)" }}
      >
        {member.initials}
      </span>
      )}
    </div>
  );
}

function Cartao({
  member,
  ativo,
  denso = false,
  onAbrir,
}: {
  member: TeamMember;
  ativo: boolean;
  /** Muitas pessoas na tela: só o nome, o papel fica no perfil. */
  denso?: boolean;
  onAbrir: (member: TeamMember) => void;
}) {
  return (
    <button
      type="button"
      tabIndex={ativo ? undefined : -1}
      onClick={(event) => {
        if (!ativo) return;
        event.stopPropagation();
        onAbrir(member);
      }}
      aria-label={`Ver o perfil de ${member.name}`}
      title="Ver perfil"
      className="group flex h-full w-full flex-col overflow-hidden rounded-tr-[1.75rem] bg-background text-left transition-colors hover:bg-alternative/50"
    >
      <div className="relative h-32 w-full shrink-0 overflow-hidden bg-alternative/45 sm:h-36 lg:h-auto lg:min-h-0 lg:flex-1">
        <Retrato
          member={member}
          fallbackSrc={member.casualPhotoSrc}
          semIniciais={denso}
          sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 20vw"
        />
      </div>
      <div className={`shrink-0 ${denso ? "px-2.5 py-2" : "px-3 py-2.5"}`}>
        {!denso && (
          <p className="truncate font-display text-sm font-medium text-secondary">
            {member.role}
          </p>
        )}
        <h3
          className={`line-clamp-2 font-display font-semibold leading-tight text-text group-hover:underline ${
            denso ? "text-sm" : "mt-0.5 text-base lg:text-lg"
          }`}
        >
          {member.name}
        </h3>
      </div>
    </button>
  );
}

/**
 * Todo mundo divide o espaço por igual. Até 3 pessoas, uma linha; a partir de
 * 4, mais linhas, equilibradas (4 vira 2 + 2; 22 vira 6 + 6 + 5 + 5). No
 * carrossel do computador a grade ocupa a altura que sobra na tela, então a
 * frente inteira aparece de uma vez.
 */
function Grade({
  membros,
  ativo = true,
  cheio = false,
  onAbrir,
}: {
  membros: TeamMember[];
  ativo?: boolean;
  /** Ocupa a altura do contêiner (carrossel). */
  cheio?: boolean;
  onAbrir: (member: TeamMember) => void;
}) {
  const n = membros.length;
  const nLinhas = n <= 3 ? 1 : Math.max(2, Math.ceil(n / 6));
  const base = Math.floor(n / nLinhas);
  const sobra = n % nLinhas;
  const linhas: TeamMember[][] = [];
  let pos = 0;
  for (let l = 0; l < nLinhas; l += 1) {
    const k = base + (l < sobra ? 1 : 0);
    linhas.push(membros.slice(pos, pos + k));
    pos += k;
  }
  return (
    <div
      className={`mt-6 flex flex-col gap-3 ${cheio ? "lg:min-h-0 lg:flex-1" : ""}`}
    >
      {linhas.map((linha, l) => (
        <div
          key={l}
          className={`grid grid-cols-2 gap-3 sm:grid-cols-3 lg:flex ${
            cheio ? "lg:min-h-0 lg:flex-1" : "lg:h-56"
          }`}
        >
          {linha.map((member) => (
            <div key={member.id} className="min-w-0 lg:flex-1">
              <Cartao
                member={member}
                ativo={ativo}
                denso={nLinhas >= 3}
                onAbrir={onAbrir}
              />
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

const TITULO_DO_CURSO: Record<string, string> = Object.fromEntries(
  COURSES_CATALOG.map((c) => [c.slug, c.title]),
);

/**
 * Cartão de docente ou monitor: foto quadrada à esquerda e, à direita, uma
 * linha de contexto (o curso inteiro, ou a função) e o nome da pessoa.
 */
function CartaoProfessor({
  member,
  contexto,
  ativo,
  onAbrir,
}: {
  member: TeamMember;
  contexto: string;
  ativo: boolean;
  onAbrir: (member: TeamMember) => void;
}) {
  return (
    <button
      type="button"
      tabIndex={ativo ? undefined : -1}
      onClick={(event) => {
        if (!ativo) return;
        event.stopPropagation();
        onAbrir(member);
      }}
      aria-label={`Ver o perfil de ${member.name}, ${contexto}`}
      title="Ver perfil"
      className="group flex h-full min-h-14 w-full items-stretch gap-3 overflow-hidden rounded-tr-[1.25rem] bg-background p-1 text-left transition-colors hover:bg-alternative/50"
    >
      <div className="relative aspect-square h-full shrink-0 overflow-hidden rounded-tr-[0.9rem] bg-alternative/45">
        <Retrato
          member={member}
          fallbackSrc={member.casualPhotoSrc}
          semIniciais
          sizes="7rem"
        />
      </div>
      <div className="flex min-w-0 flex-col justify-center py-1 pr-1">
        <p className="font-display text-[0.8125rem] font-medium leading-tight text-secondary">
          {contexto}
        </p>
        <p className="mt-1 font-display text-sm font-semibold leading-tight text-text group-hover:underline">
          {member.name}
        </p>
      </div>
    </button>
  );
}

interface Coluna {
  titulo: string;
  itens: Array<{ member: TeamMember; contexto: string }>;
}

/** Colunas lado a lado; no carrossel, cabem numa tela. */
function colunasDo(grupo: TeamGroup, todos: TeamMember[]): Coluna[] | null {
  const membros = membrosDo(grupo, todos);
  if (grupo === "cursos-longos") {
    // Uma coluna por curso: docentes e depois monitores.
    return COURSES_CATALOG.filter((c) => c.modality === "extensivo").map(
      (curso) => ({
        titulo: curso.title,
        itens: membros
          .filter((m) => m.course === curso.slug)
          .sort((a, b) => (a.duty === b.duty ? 0 : a.duty === "docente" ? -1 : 1))
          .map((member) => ({
            member,
            contexto: member.duty === "monitor" ? "Monitoria" : "Docente",
          })),
      }),
    );
  }
  if (grupo === "minicursos") {
    // Um semestre por coluna, na ordem da grade; quem dá um minicurso nos dois
    // semestres aparece nas duas. Os monitores ficam na última coluna.
    const semestres = MINICOURSE_PERIODS.map((period) => ({
      titulo: period.title.split(" de ")[0],
      itens: minicoursesInOrder(period).flatMap((slug) =>
        membros
          .filter((m) => m.course === slug && m.duty === "docente")
          .map((member) => ({ member, contexto: TITULO_DO_CURSO[slug] ?? slug })),
      ),
    }));
    const monitores = {
      titulo: "Monitores",
      itens: membros
        .filter((m) => m.duty === "monitor")
        .map((member) => ({ member, contexto: "Monitoria" })),
    };
    return [...semestres, monitores];
  }
  return null;
}

function GradeEmColunas({
  colunas,
  ativo = true,
  cheio = false,
  onAbrir,
}: {
  colunas: Coluna[];
  ativo?: boolean;
  cheio?: boolean;
  onAbrir: (member: TeamMember) => void;
}) {
  return (
    <div
      className={`mt-6 grid grid-cols-1 gap-8 md:grid-cols-3 lg:gap-6 ${
        cheio ? "lg:min-h-0 lg:flex-1" : ""
      }`}
    >
      {colunas.map((coluna) => (
        <div key={coluna.titulo} className="flex min-h-0 flex-col">
          <h3 className="font-display text-lg font-semibold text-text">
            {coluna.titulo}
          </h3>
          <div
            className={`mt-3 grid grid-cols-1 gap-2 ${
              cheio ? "lg:min-h-0 lg:flex-1" : ""
            }`}
            style={
              cheio
                ? {
                    // Todas as colunas com a mesma altura de linha.
                    gridTemplateRows: `repeat(${Math.max(
                      ...colunas.map((c) => c.itens.length),
                    )}, minmax(0, 1fr))`,
                  }
                : undefined
            }
          >
            {coluna.itens.map(({ member, contexto }) => (
              <div key={`${coluna.titulo}-${member.id}`} className="min-w-0">
                <CartaoProfessor
                  member={member}
                  contexto={contexto}
                  ativo={ativo}
                  onAbrir={onAbrir}
                />
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

/** Perfil ampliado, aberto ao clicar num cartão. */
function Perfil({
  member,
  groups,
  onFechar,
}: {
  member: TeamMember | null;
  groups: TeamGroupMeta[];
  onFechar: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialogo = ref.current;
    if (!dialogo) return;
    if (member && !dialogo.open) dialogo.showModal();
    if (!member && dialogo.open) dialogo.close();
  }, [member]);

  const grupo = member
    ? groups.find((item) => item.id === member.group)
    : undefined;

  return (
    <dialog
      ref={ref}
      onClose={onFechar}
      onClick={(event) => {
        // Clique fora do quadro (no fundo escurecido) fecha.
        if (event.target === ref.current) onFechar();
      }}
      aria-labelledby="perfil-nome"
      className="m-auto w-[min(56rem,calc(100vw-2rem))] max-h-[calc(100dvh-2rem)] overflow-auto rounded-tr-[3rem] bg-surface p-0 text-text backdrop:bg-text/60"
    >
      {member && (
        <div className="grid grid-cols-1 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <div className="relative h-72 bg-alternative/45 md:h-auto md:min-h-[26rem]">
            <Retrato
              key={member.id}
              member={
                member.casualPhotoSrc
                  ? { ...member, photoSrc: member.casualPhotoSrc }
                  : member
              }
              fallbackSrc={member.casualPhotoSrc ? member.photoSrc : null}
              sizes="(max-width: 768px) 100vw, 22rem"
              iniciais="text-8xl"
            />
          </div>
          <div className="flex flex-col p-7 sm:p-9">
            <div className="flex items-start justify-between gap-4">
              <p className="font-display text-base font-medium text-secondary">
                {grupo?.label}
              </p>
              <button
                type="button"
                onClick={onFechar}
                className="botao botao-contorno botao-pequeno"
              >
                Fechar
              </button>
            </div>
            <h2
              id="perfil-nome"
              className="mt-3 font-display text-4xl font-semibold leading-tight tracking-tight text-text"
            >
              {member.name}
            </h2>
            <p className="mt-2 font-display text-lg font-medium text-secondary">
              {member.role}
            </p>
            {member.axiomaBio || member.currentBio ? (
              <>
                {member.axiomaBio && (
                  <div className="mt-6">
                    <h3 className="font-display text-xl font-semibold text-text">
                      No Axioma
                    </h3>
                    <p className="mt-2 whitespace-pre-line text-lg leading-relaxed text-text">
                      {member.axiomaBio}
                    </p>
                  </div>
                )}
                {member.currentBio && (
                  <div className="mt-6">
                    <h3 className="font-display text-xl font-semibold text-text">
                      Hoje
                    </h3>
                    <p className="mt-2 whitespace-pre-line text-lg leading-relaxed text-text">
                      {member.currentBio}
                    </p>
                  </div>
                )}
              </>
            ) : (
              <p className="mt-6 text-lg leading-relaxed text-text">
                {member.bio}
              </p>
            )}
            {((member.periods?.length ?? 0) > 0 ||
              (member.roles?.length ?? 0) > 0) && (
              <dl className="mt-6 space-y-2 border-t-2 border-secondary pt-5 text-base text-text">
                {(member.periods?.length ?? 0) > 0 && (
                  <div>
                    <dt className="inline font-display font-semibold">
                      Períodos:{" "}
                    </dt>
                    <dd className="inline">{member.periods?.join(", ")}</dd>
                  </div>
                )}
                {(member.roles?.length ?? 0) > 0 && (
                  <div>
                    <dt className="inline font-display font-semibold">
                      Funções:{" "}
                    </dt>
                    <dd className="inline">{member.roles?.join(", ")}</dd>
                  </div>
                )}
              </dl>
            )}
            {member.portfolioUrl && (
              <a
                href={member.portfolioUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="link-texto mt-6 self-start"
              >
                Portfólio
              </a>
            )}
            {member.contribution && (
              <div className="mt-6 border-t-2 border-secondary pt-5">
                <h3 className="font-display text-xl font-semibold text-text">
                  O que fez no Axioma
                </h3>
                <p className="mt-2 text-lg leading-relaxed text-text">
                  {member.contribution}
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </dialog>
  );
}

const SETA = {
  anterior: "M15 18l-6-6 6-6",
  proxima: "M9 18l6-6-6-6",
};

interface TeamDirectoryProps {
  groups: TeamGroupMeta[];
  members: TeamMember[];
}

export default function TeamDirectory({ groups, members }: TeamDirectoryProps) {
  // Só as frentes que têm alguém (perfis da API ou espaços reservados).
  const frentes = groups.filter((group) =>
    members.some((member) => member.group === group.id),
  );
  const [indice, setIndice] = useState(0);
  const inicioDoArraste = useRef<number | null>(null);
  const [perfil, setPerfil] = useState<TeamMember | null>(null);
  if (frentes.length === 0) return null;
  const total = frentes.length;
  const grupo = frentes[indice];
  const ir = (passo: number) =>
    setIndice((atual) => (atual + passo + total) % total);

  function teclado(event: KeyboardEvent<HTMLElement>) {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      ir(-1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      ir(1);
    }
  }

  return (
    <div className="px-4 pb-16 pt-10 sm:px-6 lg:px-12 lg:pb-24 lg:pt-12">
      <div className="mx-auto max-w-pagina">
        {/* Uma frente por vez, passando pelas setas. */}
        <section
          aria-roledescription="carrossel"
          aria-label="Equipe do Projeto Axioma, uma frente por vez"
          tabIndex={0}
          onKeyDown={teclado}
          className="outline-none lg:flex lg:h-[calc(100svh-8.5rem)] lg:min-h-[34rem] lg:flex-col"
        >
          <div className="flex flex-wrap items-end justify-between gap-6">
            <div>
              <h1 className="font-display text-base font-medium text-secondary">
                Equipe
              </h1>
              <h2
                aria-live="polite"
                className="mt-1 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl"
              >
                {grupo.label}
              </h2>
            </div>

            <div className="flex items-center gap-3">
              <span className="mr-1 font-display text-base font-medium text-text">
                {indice + 1} de {total}
              </span>
              {(["anterior", "proxima"] as const).map((lado) => (
                <button
                  key={lado}
                  type="button"
                  onClick={() => ir(lado === "anterior" ? -1 : 1)}
                  aria-label={
                    lado === "anterior" ? "Frente anterior" : "Próxima frente"
                  }
                  className="botao botao-contorno botao-pequeno w-11 px-0"
                >
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    className="h-5 w-5"
                  >
                    <path
                      d={SETA[lado]}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>
              ))}
            </div>
          </div>

          <div
            role="tablist"
            aria-label="Escolher a frente da equipe"
            className="-mx-4 mt-6 flex gap-3 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0"
          >
            {frentes.map((item, i) => (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={i === indice}
                onClick={() => setIndice(i)}
                className={`botao botao-pequeno shrink-0 ${
                  i === indice ? "botao-principal" : "botao-contorno"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {/*
            Carrossel com espiada: a frente atual fica no meio e as vizinhas
            aparecem cortadas dos lados. Passa pelas setas, pelas abas, pelo
            teclado, arrastando para o lado ou clicando numa vizinha.
          */}
          <div
            className="relative mt-6 overflow-hidden lg:min-h-0 lg:flex-1 [--peek-base:86%] [--peek-offset:7%] [--peek-step:90%] lg:[--peek-base:70%] lg:[--peek-offset:15%] lg:[--peek-step:73%]"
            style={{ touchAction: "pan-y" }}
            onPointerDown={(event) => {
              inicioDoArraste.current = event.clientX;
            }}
            onPointerUp={(event) => {
              const inicio = inicioDoArraste.current;
              inicioDoArraste.current = null;
              if (inicio === null) return;
              const delta = event.clientX - inicio;
              if (Math.abs(delta) > 50) ir(delta < 0 ? 1 : -1);
            }}
            onPointerCancel={() => {
              inicioDoArraste.current = null;
            }}
          >
            <div
              className="flex items-start transition-transform duration-500 lg:h-full lg:items-stretch ease-[cubic-bezier(0.16,1,0.3,1)] motion-reduce:transition-none"
              style={{
                transform: `translateX(calc(var(--peek-offset) - ${indice} * var(--peek-step)))`,
              }}
            >
              {frentes.map((item, i) => {
                const atual = i === indice;
                return (
                  <div
                    key={item.id}
                    role="tabpanel"
                    aria-label={item.label}
                    aria-hidden={!atual}
                    onClick={atual ? undefined : () => setIndice(i)}
                    className={`flex shrink-0 flex-col lg:h-full transition-[opacity,transform] duration-500 ease-[cubic-bezier(0.16,1,0.3,1)] motion-reduce:transition-none ${
                      atual
                        ? "opacity-100"
                        : "scale-[0.94] cursor-pointer opacity-40 hover:opacity-60"
                    }`}
                    style={{
                      flexBasis: "var(--peek-base)",
                      marginRight: "calc(var(--peek-step) - var(--peek-base))",
                    }}
                  >
                    <p className="max-w-3xl text-base leading-relaxed text-text lg:truncate">
                      {item.description}
                    </p>
                    {colunasDo(item.id, members) ? (
                      <GradeEmColunas
                        colunas={colunasDo(item.id, members) ?? []}
                        ativo={atual}
                        cheio
                        onAbrir={setPerfil}
                      />
                    ) : (
                      <Grade
                        membros={membrosDo(item.id, members)}
                        ativo={atual}
                        cheio
                        onAbrir={setPerfil}
                      />
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* Todo mundo, descendo a página. */}
        <div className="mt-24">
          <Friso variante={2} />
          <h2 className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
            Toda a equipe
          </h2>

          {frentes.map((item) => (
            <section
              key={item.id}
              aria-labelledby={`grupo-${item.id}`}
              className="mt-14 border-t-2 border-secondary pt-7"
            >
              <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
                <h3
                  id={`grupo-${item.id}`}
                  className="font-display text-3xl font-semibold text-text sm:text-4xl"
                >
                  {item.label}
                </h3>
                <p className="max-w-md text-base leading-relaxed text-text">
                  {item.description}
                </p>
              </div>
              {colunasDo(item.id, members) ? (
                <GradeEmColunas
                  colunas={colunasDo(item.id, members) ?? []}
                  onAbrir={setPerfil}
                />
              ) : (
                <Grade membros={membrosDo(item.id, members)} onAbrir={setPerfil} />
              )}
            </section>
          ))}
        </div>
      </div>
      <Perfil
        member={perfil}
        groups={groups}
        onFechar={() => setPerfil(null)}
      />
    </div>
  );
}
