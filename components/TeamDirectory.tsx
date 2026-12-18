"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { EDITION_CONFIG } from "@/config/edition";
import { ACCENT_STYLES } from "@/lib/theme";
import type { TeamGroup, TeamGroupMeta, TeamMember } from "@/types";

type TeamFilter = "todos" | TeamGroup;

interface TeamDirectoryProps {
  groups: TeamGroupMeta[];
  members: TeamMember[];
}

function hasFullBio(member: TeamMember): boolean {
  return Boolean(member.axiomaBio || member.currentBio || member.portfolioUrl);
}

export default function TeamDirectory({ groups, members }: TeamDirectoryProps) {
  const [activeGroup, setActiveGroup] = useState<TeamFilter>("todos");
  const [selected, setSelected] = useState<TeamMember | null>(null);
  const [failedPhotos, setFailedPhotos] = useState<Record<string, true>>({});
  const dialogRef = useRef<HTMLDialogElement>(null);

  function markPhotoFailed(src: string) {
    setFailedPhotos((prev) => (prev[src] ? prev : { ...prev, [src]: true }));
  }

  useEffect(() => {
    if (selected && dialogRef.current && !dialogRef.current.open) {
      dialogRef.current.showModal();
    }
  }, [selected]);

  const modalPhotoSrc = selected
    ? ((selected.casualPhotoSrc && !failedPhotos[selected.casualPhotoSrc]
        ? selected.casualPhotoSrc
        : null) ??
      (selected.photoSrc && !failedPhotos[selected.photoSrc]
        ? selected.photoSrc
        : null))
    : null;

  const groupsWithMembers = groups.filter((group) =>
    members.some((member) => member.group === group.id),
  );
  // Numera só as seções que aparecem, para não pular de 02 para 05.
  const sectionNumbers = new Map(
    groupsWithMembers.map((group, index) => [
      group.id,
      String(index + 1).padStart(2, "0"),
    ]),
  );
  const visibleGroups =
    activeGroup === "todos"
      ? groupsWithMembers
      : groupsWithMembers.filter((group) => group.id === activeGroup);

  return (
    <div className="bg-background px-4 py-12 sm:px-6 lg:py-20">
      <div className="mx-auto max-w-6xl">
        <div className="border-b border-secondary/15 pb-10">
          <Link
            href="/"
            className="inline-flex items-center gap-2 font-mono text-xs font-medium text-secondary/80 transition-colors hover:text-primary"
          >
            <span aria-hidden="true">←</span>
            Voltar ao início
          </Link>

          <p className="mt-6 font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Equipe · {EDITION_CONFIG.editionLabel}
          </p>
          <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-5xl">
            Quem faz o Projeto Axioma
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-text/80 sm:text-lg">
            Conheça quem coordena, dá aula e organiza o projeto no IMPA Tech, e
            quem ajudou a construí-lo.
          </p>

          <div
            role="tablist"
            aria-label="Filtrar integrantes por frente"
            className="mt-8 flex flex-wrap gap-2"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeGroup === "todos"}
              onClick={() => setActiveGroup("todos")}
              className={`rounded-lg border px-4 py-2 text-sm font-semibold transition-colors ${
                activeGroup === "todos"
                  ? "border-secondary bg-secondary text-white"
                  : "border-secondary/20 bg-surface text-secondary hover:border-primary"
              }`}
            >
              Toda a equipe
            </button>

            {groupsWithMembers.map((group) => {
              const isSelected = activeGroup === group.id;
              return (
                <button
                  key={group.id}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => setActiveGroup(group.id)}
                  className={`rounded-lg border px-4 py-2 text-sm font-semibold transition-colors ${
                    isSelected
                      ? "border-secondary bg-secondary text-white"
                      : "border-secondary/20 bg-surface text-secondary hover:border-primary"
                  }`}
                >
                  {group.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="divide-y divide-secondary/15">
          {visibleGroups.map((group) => {
            const groupMembers = members.filter(
              (member) => member.group === group.id,
            );
            return (
              <section key={group.id} className="py-12 lg:py-16">
                <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
                  <div>
                    <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
                      {sectionNumbers.get(group.id)} / {group.label}
                    </p>
                    <h2 className="mt-1 font-display text-2xl font-bold text-secondary sm:text-3xl">
                      {group.label}
                    </h2>
                  </div>
                  <p className="max-w-md text-sm leading-relaxed text-text/75">
                    {group.description}
                  </p>
                </div>

                <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
                  {groupMembers.map((member) => {
                    const accent = ACCENT_STYLES[member.accent];
                    const cardPhotoSrc =
                      member.photoSrc && !failedPhotos[member.photoSrc]
                        ? member.photoSrc
                        : null;
                    return (
                      <article
                        key={member.id}
                        className="flex flex-col overflow-hidden rounded-2xl border border-secondary/15 bg-surface shadow-sm"
                      >
                        <div className="relative aspect-[4/5] w-full overflow-hidden border-b border-secondary/10 bg-background">
                          {cardPhotoSrc ? (
                            <Image
                              src={cardPhotoSrc}
                              alt={member.photoAlt}
                              fill
                              unoptimized
                              sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 33vw"
                              className="object-cover"
                              onError={() => markPhotoFailed(cardPhotoSrc)}
                            />
                          ) : (
                            <div className="relative flex h-full w-full items-center justify-center overflow-hidden">
                              <div
                                aria-hidden="true"
                                className="pointer-events-none absolute inset-0 opacity-35 [background-image:linear-gradient(to_right,rgba(51,92,103,0.08)_1px,transparent_1px),linear-gradient(to_bottom,rgba(51,92,103,0.08)_1px,transparent_1px)] [background-size:28px_28px]"
                              />
                              <div
                                aria-hidden="true"
                                className={`pointer-events-none absolute -right-8 -top-8 h-32 w-32 rounded-bl-full ${accent.shapeSecondary}`}
                              />
                              <div
                                aria-hidden="true"
                                className={`pointer-events-none absolute -left-8 -bottom-8 h-28 w-28 rounded-tr-full ${accent.shapePrimary}`}
                              />
                              <span className="relative flex h-20 w-20 items-center justify-center rounded-full border border-secondary/20 bg-surface font-display text-2xl font-bold text-secondary shadow-sm">
                                {member.initials}
                              </span>
                            </div>
                          )}
                        </div>

                        <div className="flex flex-1 flex-col p-5">
                          <p className="font-mono text-xs font-medium text-primary">
                            {member.role}
                          </p>
                          <h3 className="mt-1.5 font-display text-xl font-bold text-secondary">
                            {member.name}
                          </h3>
                          <p
                            className={`mt-2.5 text-sm leading-relaxed text-text/80 ${
                              hasFullBio(member) ? "line-clamp-4" : ""
                            }`}
                          >
                            {member.bio}
                          </p>
                          {hasFullBio(member) && (
                            <button
                              type="button"
                              onClick={() => setSelected(member)}
                              className="mt-4 self-start rounded-lg border border-secondary/25 px-3 py-1.5 text-sm font-semibold text-secondary transition-colors hover:border-primary hover:text-primary"
                              aria-haspopup="dialog"
                            >
                              Ver bio
                              <span className="sr-only"> de {member.name}</span>
                            </button>
                          )}
                        </div>
                      </article>
                    );
                  })}
                </div>
              </section>
            );
          })}
        </div>
      </div>

      <dialog
        ref={dialogRef}
        aria-labelledby="bio-titulo"
        onClose={() => setSelected(null)}
        onClick={(event) => {
          if (event.target === event.currentTarget) dialogRef.current?.close();
        }}
        className="m-auto max-h-[90dvh] w-[min(92vw,40rem)] overflow-y-auto rounded-2xl border border-secondary/15 bg-surface p-0 text-text shadow-xl backdrop:bg-secondary/40"
      >
        {selected && (
          <div className="p-6 sm:p-8">
            <div className="flex items-start gap-4">
              <div className="relative flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-full border border-secondary/15 bg-background font-display text-lg font-bold text-secondary">
                {modalPhotoSrc ? (
                  <Image
                    src={modalPhotoSrc}
                    alt={`Foto de ${selected.name}`}
                    fill
                    unoptimized
                    sizes="80px"
                    className="object-cover"
                    onError={() => markPhotoFailed(modalPhotoSrc)}
                  />
                ) : (
                  <span aria-hidden="true">{selected.initials}</span>
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className="font-mono text-xs font-medium text-primary">
                  {selected.role}
                </p>
                <h2
                  id="bio-titulo"
                  className="mt-1 font-display text-2xl font-bold text-secondary"
                >
                  {selected.name}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => dialogRef.current?.close()}
                className="rounded-lg px-2 py-1 text-sm font-semibold text-secondary/80 hover:text-primary"
              >
                Fechar
              </button>
            </div>

            {selected.axiomaBio && (
              <section className="mt-6">
                <h3 className="font-display text-sm font-bold uppercase tracking-wide text-secondary">
                  No Axioma
                </h3>
                <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-text/85">
                  {selected.axiomaBio}
                </p>
              </section>
            )}

            {selected.currentBio && (
              <section className="mt-5">
                <h3 className="font-display text-sm font-bold uppercase tracking-wide text-secondary">
                  Hoje
                </h3>
                <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-text/85">
                  {selected.currentBio}
                </p>
              </section>
            )}

            {((selected.periods?.length ?? 0) > 0 || (selected.roles?.length ?? 0) > 0) && (
              <dl className="mt-5 grid gap-3 text-sm sm:grid-cols-2">
                {(selected.periods?.length ?? 0) > 0 && (
                  <div>
                    <dt className="font-semibold text-secondary">Períodos</dt>
                    <dd className="mt-0.5 text-text/80">
                      {selected.periods?.join(", ")}
                    </dd>
                  </div>
                )}
                {(selected.roles?.length ?? 0) > 0 && (
                  <div>
                    <dt className="font-semibold text-secondary">No projeto</dt>
                    <dd className="mt-0.5 text-text/80">
                      {selected.roles?.join(", ")}
                    </dd>
                  </div>
                )}
              </dl>
            )}

            {selected.portfolioUrl && (
              <a
                href={selected.portfolioUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-6 inline-flex rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-primary"
              >
                Portfólio
                <span className="sr-only"> de {selected.name} (abre em outra aba)</span>
              </a>
            )}
          </div>
        )}
      </dialog>
    </div>
  );
}
