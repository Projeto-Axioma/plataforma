import type { MinicoursePeriod } from "@/types";

/**
 * Grade prevista dos minicursos em 2027.
 *
 * Fonte: planilha "Grade minicursos axioma 2027" do Drive do projeto, lida em
 * 18/12/2026. A planilha traz os sábados sem o ano; todos caem em sábados de
 * 2027. É uma previsão: as datas podem mudar, e a própria planilha avisa que
 * o segundo semestre deixou sábados livres por causa da OBMEP e do ENEM.
 * Esses sábados livres ficam em `skippedSaturdays`: a grade os ignora, para
 * não sobrar coluna vazia no calendário.
 *
 * Cada sábado tem duas aulas (`row` 0 e 1). Sessões de prática ("Praticando…")
 * contam como parte do minicurso correspondente.
 */
export const MINICOURSE_PERIODS: MinicoursePeriod[] = [
  {
    id: "2027-1",
    title: "1º semestre de 2027",
    cycleLabel: "Ciclo 2027.1",
    monthsLabel: "março a julho",
    note: "As datas deste semestre já estão definidas.",
    firstSaturday: "2027-03-13",
    saturdays: 19,
    blocks: [
      { kind: "abertura", label: "Abertura", start: "2027-03-13", end: "2027-03-13", row: 0 },
      { kind: "minicurso", slug: "introducao-as-provas-matematicas", start: "2027-03-20", end: "2027-03-27", row: 0 },
      { kind: "minicurso", slug: "combinatoria", start: "2027-04-03", end: "2027-05-08", row: 0 },
      { kind: "avaliacao", label: "Teste", start: "2027-05-15", end: "2027-05-15", row: 0 },
      { kind: "minicurso", slug: "grupos-e-simetria", start: "2027-05-22", end: "2027-06-05", row: 0 },
      { kind: "minicurso", slug: "corpos-e-polinomios", start: "2027-06-12", end: "2027-07-03", row: 0 },
      { kind: "avaliacao", label: "Teste", start: "2027-07-10", end: "2027-07-10", row: 0 },
      { kind: "avaliacao", label: "Teste final", start: "2027-07-17", end: "2027-07-17", row: 0 },

      { kind: "minicurso", slug: "introducao-as-provas-matematicas", start: "2027-03-13", end: "2027-03-13", row: 1 },
      { kind: "minicurso", slug: "trigonometria", start: "2027-03-20", end: "2027-03-27", row: 1 },
      { kind: "minicurso", slug: "numeros-complexos", start: "2027-04-03", end: "2027-04-17", row: 1 },
      { kind: "minicurso", slug: "aritmetica-modular", start: "2027-04-24", end: "2027-05-08", row: 1 },
      { kind: "minicurso", slug: "teoria-dos-numeros", start: "2027-05-15", end: "2027-05-29", row: 1 },
      { kind: "minicurso", slug: "geometria-euclidiana", start: "2027-06-05", end: "2027-06-12", row: 1 },
      { kind: "minicurso", slug: "geometria-nao-euclidiana", start: "2027-06-19", end: "2027-07-10", row: 1 },
    ],
  },
  {
    id: "2027-2",
    title: "2º semestre de 2027",
    cycleLabel: "Ciclo 2027.2",
    monthsLabel: "agosto a dezembro",
    firstSaturday: "2027-08-14",
    saturdays: 18,
    skippedSaturdays: ["2027-11-20", "2027-11-27", "2027-12-04"],
    note: "Três sábados entre novembro e dezembro ficam sem aula por causa da OBMEP e do ENEM. Como dependem das datas dessas provas, as datas deste semestre ainda podem mudar.",
    blocks: [
      { kind: "abertura", label: "Abertura", start: "2027-08-14", end: "2027-08-14", row: 0 },
      { kind: "minicurso", slug: "introducao-as-provas-matematicas", start: "2027-08-21", end: "2027-08-21", row: 0 },
      { kind: "minicurso", slug: "planos-projetivos-finitos", start: "2027-08-28", end: "2027-09-11", row: 0 },
      { kind: "minicurso", slug: "probabilidade", start: "2027-09-18", end: "2027-10-02", row: 0 },
      { kind: "avaliacao", label: "Teste", start: "2027-10-09", end: "2027-10-09", row: 0 },
      { kind: "minicurso", slug: "diferenciabilidade", start: "2027-10-16", end: "2027-10-16", row: 0 },
      { kind: "minicurso", slug: "integral", start: "2027-10-23", end: "2027-10-30", row: 0 },
      { kind: "minicurso", slug: "probabilidade-e-martingais", start: "2027-11-06", end: "2027-11-06", row: 0 },
      { kind: "avaliacao", label: "Teste", start: "2027-11-13", end: "2027-11-13", row: 0 },
      { kind: "avaliacao", label: "Teste final", start: "2027-12-11", end: "2027-12-11", row: 0 },

      { kind: "minicurso", slug: "introducao-as-provas-matematicas", start: "2027-08-14", end: "2027-08-14", row: 1 },
      { kind: "minicurso", slug: "geometria-analitica", start: "2027-08-21", end: "2027-09-04", row: 1 },
      { kind: "minicurso", slug: "sequencias-e-series", start: "2027-09-11", end: "2027-09-25", row: 1 },
      { kind: "minicurso", slug: "limites-e-funcoes", start: "2027-10-02", end: "2027-10-02", row: 1 },
      { kind: "minicurso", slug: "diferenciabilidade", start: "2027-10-09", end: "2027-10-09", row: 1 },
      { kind: "minicurso", slug: "integral", start: "2027-10-16", end: "2027-10-16", row: 1 },
      { kind: "minicurso", slug: "probabilidade-e-martingais", start: "2027-10-23", end: "2027-10-23", row: 1 },
      { kind: "minicurso", slug: "probabilidade", start: "2027-10-30", end: "2027-10-30", row: 1 },
      { kind: "minicurso", slug: "estatistica", start: "2027-11-06", end: "2027-11-13", row: 1 },
    ],
  },
];
