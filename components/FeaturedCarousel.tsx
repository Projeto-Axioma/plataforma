"use client";

import { useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useState, type KeyboardEvent } from "react";
import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import { EDITION_CONFIG } from "@/config/edition";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";
import { ACCENT_STYLES } from "@/lib/theme";
import type { CarouselSlide } from "@/types";

const SLIDES: CarouselSlide[] = [
  {
    kind: "photo",
    id: "foto-aulas-sabado",
    eyebrow: "Vivência presencial",
    title: "Sábados de matemática no Porto Maravalley",
    description:
      "Aulas expositivas e resolução de problemas em grupo conduzem estudantes do ensino médio ao rigor e à criatividade da matemática superior.",
    mediaSlot: MEDIA_SLOTS_BY_ID["carousel-1"],
    ctaLabel: "Conhecer o projeto",
    ctaHref: "#sobre",
  },
  {
    kind: "info",
    id: "info-trilhas-formacao",
    eyebrow: "Estrutura acadêmica",
    title: "Duas frentes complementares de aprendizado",
    description:
      "O currículo do Axioma combina cursos extensivos contínuos ao longo do semestre e minicursos temáticos independentes.",
    accent: "primary",
    metrics: [
      { label: "Cursos Extensivos", value: "3 frentes" },
      { label: "Minicursos temáticos", value: "19 módulos" },
    ],
    highlights: [
      "Extensivos em Álgebra, Análise e Cálculo com Probabilidade para base estruturada.",
      "Minicursos cobrindo de Provas Matemáticas a Martingais e Planos Projetivos.",
      "Materiais organizados no repositório Projeto-Axioma/aulas.",
    ],
    ctaLabel: "Explorar os 22 temas",
    ctaHref: "#catalogo",
  },
  {
    kind: "photo",
    id: "foto-campus-maravalley",
    eyebrow: "Campus Porto Maravalley",
    title: "Vivência no IMPA Tech",
    description:
      "Os sábados acontecem no campus do IMPA Tech no Rio de Janeiro — um ambiente universitário aberto que recebe gratuitamente estudantes de escolas públicas e privadas.",
    mediaSlot: MEDIA_SLOTS_BY_ID["carousel-2"],
    ctaLabel: "Ver elegibilidade",
    ctaHref: "#para-quem",
  },
  {
    kind: "info",
    id: "info-acompanhamento",
    eyebrow: "Mentoria e supervisão",
    title: "Da sala de aula escolar ao raciocínio dedutivo",
    description:
      "Turmas conduzidas por graduandos do Bacharelado em Matemática para Tecnologia e Inovação, com acompanhamento docente do IMPA e IMPA Tech.",
    accent: "computacao",
    metrics: [
      { label: "Orientação", value: EDITION_CONFIG.coordination.orientation },
      {
        label: "Consultoria",
        value: EDITION_CONFIG.coordination.scientificConsultancy,
      },
    ],
    highlights: [
      "Foco em construção de argumentos, demonstrações e leitura matemática.",
      "Acompanhamento próximo em listas, testes e apresentações.",
      "Seleção aberta a estudantes de escolas públicas e privadas.",
    ],
    ctaLabel: "Entender a seleção",
    ctaHref: "#selecao",
  },
  {
    kind: "photo",
    id: "foto-encerramento-ciclo",
    eyebrow: "Fechamento de semestre",
    title: "Seminários, trocas e conclusão de trilha",
    description:
      "Cada ciclo reúne apresentações dos participantes e consolida o repertório adquirido ao longo das semanas de extensão.",
    mediaSlot: MEDIA_SLOTS_BY_ID["carousel-3"],
    ctaLabel: "Ver galeria",
    ctaHref: "#galeria",
  },
];

export default function FeaturedCarousel() {
  const prefersReducedMotion = useReducedMotion();
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isFocused, setIsFocused] = useState(false);

  const totalSlides = SLIDES.length;

  const goToPrevious = useCallback(() => {
    setActiveIndex((current) => (current - 1 + totalSlides) % totalSlides);
  }, [totalSlides]);

  const goToNext = useCallback(() => {
    setActiveIndex((current) => (current + 1) % totalSlides);
  }, [totalSlides]);

  const shouldAutoRotate =
    !isPaused && !isHovered && !isFocused && !prefersReducedMotion;

  useEffect(() => {
    if (!shouldAutoRotate) return;

    const timer = window.setInterval(() => {
      setActiveIndex((current) => (current + 1) % totalSlides);
    }, 6500);

    return () => window.clearInterval(timer);
  }, [shouldAutoRotate, totalSlides]);

  function handleKeyDown(event: KeyboardEvent<HTMLElement>) {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      goToPrevious();
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      goToNext();
    }
  }

  const currentSlide = SLIDES[activeIndex];
  const formattedIndex = String(activeIndex + 1).padStart(2, "0");
  const formattedTotal = String(totalSlides).padStart(2, "0");

  return (
    <section
      id="destaques"
      aria-roledescription="carrossel"
      aria-label="Destaques do Projeto Axioma"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onFocus={() => setIsFocused(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) {
          setIsFocused(false);
        }
      }}
      className="border-b border-secondary/15 bg-surface px-4 py-16 sm:px-6 lg:py-20"
    >
      <div className="mx-auto max-w-6xl">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <h2 className="font-display text-2xl font-bold text-secondary sm:text-3xl">
            Por dentro do Projeto Axioma
          </h2>

          <div className="flex items-center gap-2">
            <span
              className="mr-1 font-mono text-xs text-secondary/75"
              aria-live="polite"
            >
              {formattedIndex} / {formattedTotal}
            </span>

            <button
              type="button"
              onClick={goToPrevious}
              aria-label="Slide anterior"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-secondary/20 bg-background text-secondary transition-colors hover:border-primary hover:bg-alternative/60"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                className="h-4 w-4"
              >
                <path
                  d="M15 18l-6-6 6-6"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </button>

            <button
              type="button"
              onClick={goToNext}
              aria-label="Próximo slide"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-secondary/20 bg-background text-secondary transition-colors hover:border-primary hover:bg-alternative/60"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                className="h-4 w-4"
              >
                <path
                  d="M9 18l6-6-6-6"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </button>

            <button
              type="button"
              onClick={() => setIsPaused((prev) => !prev)}
              aria-pressed={isPaused}
              className="inline-flex h-9 items-center gap-2 rounded-lg border border-secondary/20 bg-background px-3 text-xs font-semibold text-secondary transition-colors hover:border-primary hover:bg-alternative/60"
            >
              <span
                aria-hidden="true"
                className={`h-1.5 w-1.5 rounded-full ${isPaused || prefersReducedMotion
                    ? "bg-dados"
                    : "bg-computacao"
                  }`}
              />
              {isPaused || prefersReducedMotion ? "Retomar" : "Pausar"}
            </button>
          </div>
        </div>

        <div className="rounded-2xl border border-secondary/15 bg-background p-5 shadow-sm sm:p-8">
          {currentSlide.kind === "photo" ? (
            <div className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
              <div className="lg:col-span-7">
                <EditorialMediaFrame
                  slot={currentSlide.mediaSlot}
                  aspectClass="aspect-[4/3]"
                  sizes="(max-width: 1024px) 100vw, 55vw"
                  compact
                />
              </div>

              <div className="flex flex-col justify-between lg:col-span-5">
                <div>
                  <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
                    {currentSlide.eyebrow}
                  </p>
                  <h3 className="mt-3 font-display text-2xl font-bold leading-snug text-secondary sm:text-3xl">
                    {currentSlide.title}
                  </h3>
                  <p className="mt-3 text-base leading-relaxed text-text/80">
                    {currentSlide.description}
                  </p>
                </div>

                {currentSlide.ctaLabel && currentSlide.ctaHref && (
                  <div className="mt-6">
                    <a
                      href={currentSlide.ctaHref}
                      className="inline-flex items-center gap-2 rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary"
                    >
                      {currentSlide.ctaLabel}
                      <span aria-hidden="true">→</span>
                    </a>
                  </div>
                )}
              </div>
            </div>
          ) : (
            (() => {
              const infoAccent = ACCENT_STYLES[currentSlide.accent];
              return (
                <div className="grid grid-cols-1 items-stretch gap-8 lg:grid-cols-12">
                  <div className="flex flex-col justify-between lg:col-span-6">
                    <div>
                      <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
                        {currentSlide.eyebrow}
                      </p>
                      <h3 className="mt-3 font-display text-2xl font-bold leading-snug text-secondary sm:text-3xl">
                        {currentSlide.title}
                      </h3>
                      <p className="mt-3 text-base leading-relaxed text-text/80">
                        {currentSlide.description}
                      </p>

                      <dl className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
                        {currentSlide.metrics.map((metric) => (
                          <div
                            key={metric.label}
                            className="rounded-xl border border-secondary/15 bg-surface p-4"
                          >
                            <dt className="font-mono text-xs uppercase tracking-wider text-secondary/75">
                              {metric.label}
                            </dt>
                            <dd className="mt-1 font-display text-lg font-bold text-secondary">
                              {metric.value}
                            </dd>
                          </div>
                        ))}
                      </dl>
                    </div>

                    {currentSlide.ctaLabel && currentSlide.ctaHref && (
                      <div className="mt-6">
                        <a
                          href={currentSlide.ctaHref}
                          className="inline-flex items-center gap-2 rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary"
                        >
                          {currentSlide.ctaLabel}
                          <span aria-hidden="true">→</span>
                        </a>
                      </div>
                    )}
                  </div>

                  <div className="flex flex-col justify-center rounded-xl border border-secondary/15 bg-surface p-6 lg:col-span-6">
                    <p className="font-mono text-xs font-semibold uppercase tracking-wider text-secondary/75">
                      Destaques do formato
                    </p>
                    <ul className="mt-4 space-y-3.5">
                      {currentSlide.highlights.map((highlight) => (
                        <li key={highlight} className="flex items-start gap-3">
                          <span
                            aria-hidden="true"
                            className={`mt-2 h-2 w-2 shrink-0 rounded-full ${infoAccent.dot}`}
                          />
                          <span className="text-sm leading-relaxed text-text/85 sm:text-base">
                            {highlight}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              );
            })()
          )}

          <div
            role="group"
            aria-label="Selecionar slide em destaque"
            className="mt-6 flex flex-wrap items-center gap-2 border-t border-secondary/15 pt-5"
          >
            {SLIDES.map((slide, index) => {
              const isActive = index === activeIndex;
              return (
                <button
                  key={slide.id}
                  type="button"
                  onClick={() => setActiveIndex(index)}
                  aria-label={`Ir para slide ${index + 1}: ${slide.title}`}
                  aria-current={isActive ? "true" : undefined}
                  className={`rounded-full border px-3 py-1 font-mono text-xs font-medium transition-colors ${isActive
                      ? "border-secondary bg-secondary text-white"
                      : "border-secondary/20 bg-surface text-secondary hover:border-primary"
                    }`}
                >
                  {String(index + 1).padStart(2, "0")}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
