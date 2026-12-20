"use client";

import {
  AnimatePresence,
  LazyMotion,
  MotionConfig,
  domAnimation,
  useReducedMotion,
} from "framer-motion";
import * as m from "framer-motion/m";
import Link from "next/link";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type KeyboardEvent,
} from "react";
import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import { EDITION_CONFIG } from "@/config/edition";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";
import type { CarouselSlide, MediaAccent } from "@/types";

const COR_DO_MARCADOR: Record<MediaAccent, string> = {
  primary: "text-primary",
  secondary: "text-secondary",
  computacao: "text-computacao",
  dados: "text-dados",
  fisica: "text-fisica",
};

const SLIDES: CarouselSlide[] = [
  {
    kind: "photo",
    id: "foto-aulas-sabado",
    eyebrow: "Vivência presencial",
    title: "Sábados de matemática no Porto Maravalley",
    description:
      "Aulas expositivas e resolução de problemas em grupo conduzem estudantes, do 8º ano do fundamental ao 3º ano do médio, ao rigor e à criatividade da matemática superior.",
    mediaSlot: MEDIA_SLOTS_BY_ID["carousel-1"],
    ctaLabel: "Conhecer o projeto",
    ctaHref: "/sobre",
  },
  {
    kind: "info",
    id: "info-trilhas-formacao",
    eyebrow: "Estrutura acadêmica",
    title: "Duas frentes complementares de aprendizado",
    description:
      "O currículo do Axioma combina cursos longos contínuos ao longo do ciclo e minicursos temáticos independentes.",
    accent: "primary",
    metrics: [
      { label: "Cursos longos", value: "3 cursos" },
      { label: "Minicursos temáticos", value: "19 módulos" },
    ],
    highlights: [
      "Cursos longos de Álgebra, de Análise e de Probabilidade e Cálculo para base estruturada.",
      "Minicursos cobrindo de Provas Matemáticas a Martingais e Planos Projetivos.",
      "Materiais de apoio para as aulas.",
    ],
    ctaLabel: "Ver os 22 cursos",
    ctaHref: "/catalogo",
  },
  {
    kind: "photo",
    id: "foto-campus-maravalley",
    eyebrow: "Campus Porto Maravalley",
    title: "Vivência no IMPA Tech",
    description:
      "Os sábados acontecem no campus do IMPA Tech no Rio de Janeiro — um ambiente universitário aberto que recebe gratuitamente estudantes de escolas públicas e privadas.",
    mediaSlot: MEDIA_SLOTS_BY_ID["carousel-2"],
    ctaLabel: "Ver quem pode participar",
    ctaHref: "/#para-quem",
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
    ctaHref: "/selecao",
  },
  {
    kind: "photo",
    id: "foto-encerramento-ciclo",
    eyebrow: "Fechamento de ciclo",
    title: "Seminários, trocas e conclusão de trilha",
    description:
      "Cada ciclo reúne apresentações dos participantes e consolida o repertório adquirido ao longo das semanas de extensão.",
    mediaSlot: MEDIA_SLOTS_BY_ID["carousel-3"],
    ctaLabel: "Ver galeria",
    ctaHref: "/#galeria",
  },
];

const semAssinatura = () => () => {};

function assinarVisibilidadeDaAba(avisar: () => void) {
  document.addEventListener("visibilitychange", avisar);
  return () => document.removeEventListener("visibilitychange", avisar);
}

/** Conteúdo de um slide; usado no slide visível e nas cópias que fixam a altura. */
function conteudoDoSlide(slide: CarouselSlide) {
  return slide.kind === "photo" ? (
    <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="lg:col-span-7">
        <EditorialMediaFrame
          slot={slide.mediaSlot}
          aspectClass="aspect-[4/3]"
          sizes="(max-width: 1024px) 100vw, 55vw"
          compact
        />
      </div>

      <div className="lg:col-span-5">
        <p className="rotulo">
          <Peca
            forma="semicirculo"
            className="h-2.5 w-5 shrink-0 text-primary"
          />
          {slide.eyebrow}
        </p>
        <h3 className="mt-4 font-display text-3xl font-semibold leading-tight text-text sm:text-4xl">
          {slide.title}
        </h3>
        <p className="mt-4 text-lg leading-relaxed text-text">
          {slide.description}
        </p>

        {slide.ctaLabel && slide.ctaHref && (
          <Link href={slide.ctaHref} className="botao botao-principal mt-8">
            {slide.ctaLabel}
          </Link>
        )}
      </div>
    </div>
  ) : (
    <div className="grid grid-cols-1 items-start gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="lg:col-span-6">
        <p className="rotulo">
          <Peca
            forma="semicirculo"
            className="h-2.5 w-5 shrink-0 text-primary"
          />
          {slide.eyebrow}
        </p>
        <h3 className="mt-4 font-display text-3xl font-semibold leading-tight text-text sm:text-4xl">
          {slide.title}
        </h3>
        <p className="mt-4 text-lg leading-relaxed text-text">
          {slide.description}
        </p>

        <dl className="mt-8 grid grid-cols-1 gap-x-8 gap-y-6 sm:grid-cols-2">
          {slide.metrics.map((metric) => (
            <div
              key={metric.label}
              className="border-t-2 border-secondary pt-4"
            >
              <dt className="text-base text-text">{metric.label}</dt>
              <dd className="mt-1 font-display text-2xl font-semibold leading-tight text-text">
                {metric.value}
              </dd>
            </div>
          ))}
        </dl>

        {slide.ctaLabel && slide.ctaHref && (
          <Link href={slide.ctaHref} className="botao botao-principal mt-8">
            {slide.ctaLabel}
          </Link>
        )}
      </div>

      <div className="lg:col-span-6 lg:pt-10">
        <p className="font-display text-xl font-semibold text-text">
          Destaques do formato
        </p>
        <ul className="mt-5 space-y-4">
          {slide.highlights.map((highlight) => (
            <li key={highlight} className="group flex items-start gap-3.5">
              <Peca
                forma="quarto"
                className={`peca-gira mt-1.5 h-4 w-4 shrink-0 ${COR_DO_MARCADOR[slide.accent]}`}
              />
              <span className="text-[1.0625rem] leading-relaxed text-text">
                {highlight}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default function FeaturedCarousel() {
  // No servidor e na hidratação vale "sem preferência"; a preferência real do
  // visitante entra logo depois. Sem isso o rótulo do botão diverge
  // ("Pausar" no servidor, "Retomar" no cliente) e o React acusa o erro.
  const hidratado = useSyncExternalStore(
    semAssinatura,
    () => true,
    () => false,
  );
  const prefersReducedMotion = useReducedMotion() === true && hidratado;
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isFocused, setIsFocused] = useState(false);

  // A troca automática só roda com a seção na tela e a aba à vista. Ao voltar,
  // o efeito abaixo recria o intervalo e os 6,5 s contam do zero.
  const secaoRef = useRef<HTMLElement>(null);
  const [naTela, setNaTela] = useState(
    () => typeof IntersectionObserver === "undefined",
  );
  const abaVisivel = useSyncExternalStore(
    assinarVisibilidadeDaAba,
    () => document.visibilityState === "visible",
    () => true,
  );

  useEffect(() => {
    const secao = secaoRef.current;
    if (!secao || typeof IntersectionObserver === "undefined") return;
    const observador = new IntersectionObserver(([entrada]) =>
      setNaTela(entrada.isIntersecting),
    );
    observador.observe(secao);
    return () => observador.disconnect();
  }, []);

  const totalSlides = SLIDES.length;

  const goToPrevious = useCallback(() => {
    setActiveIndex((current) => (current - 1 + totalSlides) % totalSlides);
  }, [totalSlides]);

  const goToNext = useCallback(() => {
    setActiveIndex((current) => (current + 1) % totalSlides);
  }, [totalSlides]);

  const shouldAutoRotate =
    !isPaused &&
    !isHovered &&
    !isFocused &&
    !prefersReducedMotion &&
    naTela &&
    abaVisivel;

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

  return (
    <section
      ref={secaoRef}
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
      className="bg-background px-4 py-14 sm:px-6 lg:px-12 lg:py-20"
    >
      <div className="mx-auto max-w-pagina">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <Friso variante={3} />
            <h2 className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
              Por dentro do Projeto Axioma
            </h2>
          </div>

          <div className="flex items-center gap-3">
            <span
              className="mr-1 font-display text-base font-medium text-text"
              aria-live="polite"
            >
              {activeIndex + 1} de {totalSlides}
            </span>

            <button
              type="button"
              onClick={goToPrevious}
              aria-label="Slide anterior"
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
              className="botao botao-contorno botao-pequeno"
            >
              {isPaused || prefersReducedMotion ? "Retomar" : "Pausar"}
            </button>
          </div>
        </div>

        <div className="mt-12">
          {/* Troca de slide: o que sai some rápido, o que entra chega do lado e assenta. */}
          {/*
            Altura fixa: todos os slides ficam empilhados na mesma célula, os
            de fora invisíveis, e a caixa assume a altura do maior. Assim a
            página não pula quando o slide muda.
          */}
          <div className="grid">
            {SLIDES.map((slide) => (
              <div
                key={slide.id}
                aria-hidden="true"
                inert
                className="invisible [grid-area:1/1]"
              >
                {conteudoDoSlide(slide)}
              </div>
            ))}
            <div className="[grid-area:1/1]">
              {/* Só o necessário do framer (animação e saída), carregado junto. */}
              <LazyMotion features={domAnimation} strict>
              <MotionConfig reducedMotion="user">
                <AnimatePresence mode="wait" initial={false}>
                  <m.div
                    key={currentSlide.id}
                    initial={{ opacity: 0, x: 18 }}
                    animate={{
                      opacity: 1,
                      x: 0,
                      transition: { duration: 0.32, ease: [0.16, 1, 0.3, 1] },
                    }}
                    exit={{
                      opacity: 0,
                      x: -12,
                      transition: { duration: 0.16, ease: "easeIn" },
                    }}
                  >
                    {conteudoDoSlide(currentSlide)}
                  </m.div>
                </AnimatePresence>
              </MotionConfig>
              </LazyMotion>
            </div>
          </div>

          <div
            role="group"
            aria-label="Selecionar slide em destaque"
            className="mt-12 flex flex-wrap items-end gap-3"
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
                  className="group relative h-[3.4rem] w-11"
                >
                  <Peca
                    forma="arco"
                    className={`absolute inset-0 h-full w-full transition-colors ${
                      isActive
                        ? "text-secondary"
                        : "text-alternative group-hover:text-primary"
                    }`}
                  />
                  <span
                    className={`absolute inset-x-0 bottom-2 text-center font-display text-xl font-semibold leading-none ${
                      isActive ? "text-white" : "text-text"
                    }`}
                  >
                    {index + 1}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
