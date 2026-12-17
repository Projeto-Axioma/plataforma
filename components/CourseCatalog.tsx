"use client";

import { useMemo, useState } from "react";
import type { CourseCatalogResult, CourseModality } from "@/types";

type ModalityFilter = "todos" | CourseModality;

const DEFAULT_VISIBLE_COUNT = 9;

interface CourseCatalogProps {
  catalog: CourseCatalogResult;
}

export default function CourseCatalog({ catalog }: CourseCatalogProps) {
  const [modalityFilter, setModalityFilter] = useState<ModalityFilter>("todos");
  const [showAll, setShowAll] = useState(false);

  const { extensivosCount, minicursosCount } = useMemo(() => {
    let extensivos = 0;
    let minicursos = 0;
    for (const course of catalog.courses) {
      if (course.modality === "extensivo") extensivos += 1;
      else minicursos += 1;
    }
    return { extensivosCount: extensivos, minicursosCount: minicursos };
  }, [catalog.courses]);

  const filteredCourses = useMemo(() => {
    if (modalityFilter === "todos") return catalog.courses;
    return catalog.courses.filter(
      (course) => course.modality === modalityFilter,
    );
  }, [catalog.courses, modalityFilter]);

  const shouldSlice =
    modalityFilter === "todos" &&
    !showAll &&
    filteredCourses.length > DEFAULT_VISIBLE_COUNT;

  const displayedCourses = shouldSlice
    ? filteredCourses.slice(0, DEFAULT_VISIBLE_COUNT)
    : filteredCourses;

  const tabs: Array<{ id: ModalityFilter; label: string; count: number }> = [
    { id: "todos", label: "Todos", count: catalog.courses.length },
    { id: "extensivo", label: "Cursos Extensivos", count: extensivosCount },
    { id: "minicurso", label: "Minicursos", count: minicursosCount },
  ];

  return (
    <section
      id="catalogo"
      className="border-b border-secondary/15 bg-surface px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mx-auto max-w-6xl">
        <div className="max-w-2xl">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            04 / Catálogo de cursos
          </p>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Trilhas de extensão e minicursos
          </h2>
          <p className="mt-3 text-base leading-relaxed text-text/80">
            Temas trabalhados pelo Projeto Axioma entre frentes extensivas
            semestrais e minicursos modulares.
          </p>
        </div>

        {/* Faixa compacta de status e requisitos para sincronização automática */}
        <details className="mt-6 rounded-xl border border-dados/45 bg-dados/12 px-4 py-3 text-sm">
          <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 font-medium text-secondary">
            <span className="inline-flex items-center gap-2 font-mono text-xs">
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full bg-dados"
              />
              {catalog.source === "static"
                ? `Vitrine estática · ${catalog.courses.length} cursos (${catalog.repoName})`
                : `Sincronizado com ${catalog.repoName}`}
            </span>
            <span className="font-mono text-xs underline decoration-primary underline-offset-4">
              Ver requisitos de sincronização
            </span>
          </summary>

          <ul className="mt-3 grid grid-cols-1 gap-3 border-t border-dados/30 pt-3 md:grid-cols-2">
            {catalog.syncRequirements.map((req) => (
              <li key={req.id} className="text-xs leading-relaxed text-text/85">
                <strong className="font-semibold text-secondary">
                  {req.label}:
                </strong>{" "}
                {req.detail}
              </li>
            ))}
          </ul>
        </details>

        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-b border-secondary/15 pb-5">
          <div
            role="tablist"
            aria-label="Filtrar catálogo por modalidade"
            className="flex flex-wrap items-center gap-2"
          >
            {tabs.map((tab) => {
              const isSelected = modalityFilter === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => setModalityFilter(tab.id)}
                  className={`inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-semibold transition-colors ${
                    isSelected
                      ? "border-secondary bg-secondary text-white"
                      : "border-secondary/20 bg-background text-secondary hover:border-primary"
                  }`}
                >
                  <span>{tab.label}</span>
                  <span
                    className={`font-mono text-xs ${
                      isSelected ? "text-white/80" : "text-secondary/70"
                    }`}
                  >
                    {tab.count}
                  </span>
                </button>
              );
            })}
          </div>

          <p className="font-mono text-xs text-secondary/75" aria-live="polite">
            Exibindo {displayedCourses.length} de {filteredCourses.length} cursos
          </p>
        </div>

        <div className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {displayedCourses.map((course) => (
            <article
              key={course.slug}
              className="flex flex-col rounded-2xl border border-secondary/15 bg-background p-5 transition-colors hover:border-primary/50"
            >
              <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-primary">
                {course.modality === "extensivo" ? "Extensivo" : "Minicurso"} ·{" "}
                {course.area}
              </p>
              <h3 className="mt-2 font-display text-lg font-bold text-secondary">
                {course.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-text/80">
                {course.summary}
              </p>
            </article>
          ))}
        </div>

        {modalityFilter === "todos" &&
          filteredCourses.length > DEFAULT_VISIBLE_COUNT && (
            <div className="mt-8 flex justify-center">
              <button
                type="button"
                onClick={() => setShowAll((prev) => !prev)}
                className="rounded-lg border border-secondary/25 bg-background px-5 py-2.5 text-sm font-semibold text-secondary transition-colors hover:border-primary hover:bg-white"
              >
                {showAll
                  ? "Mostrar menos"
                  : `Mostrar todos os ${filteredCourses.length} cursos`}
              </button>
            </div>
          )}
      </div>
    </section>
  );
}
