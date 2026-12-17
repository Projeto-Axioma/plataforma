"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { EDITION_CONFIG } from "@/config/edition";
import { TEAM_GROUPS, TEAM_MEMBERS } from "@/config/team";
import { ACCENT_STYLES } from "@/lib/theme";
import type { TeamGroup } from "@/types";

type TeamFilter = "todos" | TeamGroup;

export default function TeamDirectory() {
  const [activeGroup, setActiveGroup] = useState<TeamFilter>("todos");

  const visibleGroups =
    activeGroup === "todos"
      ? TEAM_GROUPS
      : TEAM_GROUPS.filter((group) => group.id === activeGroup);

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
            Conheça a coordenação acadêmica, os professores e a equipe de
            organização que mantêm o projeto ativo no IMPA Tech.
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

            {TEAM_GROUPS.map((group) => {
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
            const members = TEAM_MEMBERS.filter(
              (member) => member.group === group.id,
            );
            return (
              <section key={group.id} className="py-12 lg:py-16">
                <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
                  <div>
                    <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
                      {group.number} / {group.label}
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
                  {members.map((member) => {
                    const accent = ACCENT_STYLES[member.accent];
                    return (
                      <article
                        key={member.id}
                        className="flex flex-col overflow-hidden rounded-2xl border border-secondary/15 bg-surface shadow-sm"
                      >
                        <div className="relative aspect-[4/5] w-full overflow-hidden border-b border-secondary/10 bg-background">
                          {member.photoSrc ? (
                            <Image
                              src={member.photoSrc}
                              alt={member.photoAlt}
                              fill
                              sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 33vw"
                              className="object-cover"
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
                          <p className="mt-2.5 text-sm leading-relaxed text-text/80">
                            {member.bio}
                          </p>
                        </div>
                      </article>
                    );
                  })}
                </div>
              </section>
            );
          })}
        </div>

        <p className="mt-4 border-t border-secondary/15 pt-6 font-mono text-xs text-secondary/70">
          Perfis e fotografias configuráveis em config/team.ts e
          public/images/equipe/.
        </p>
      </div>
    </div>
  );
}
