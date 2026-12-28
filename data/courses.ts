import type { CourseItem } from "@/types";

/*
 * Seis cursos ainda não têm ementa em Projeto-Axioma/aulas. O README diz "A definir"
 * em combinatoria, corpos-e-polinomios, geometria-analitica, grupos-e-simetria e
 * probabilidade-e-martingais, e calculo-com-probabilidade não tem pasta.
 */

export const COURSES_CATALOG: CourseItem[] = [
  // Cursos Longos (3)
  {
    slug: "algebra",
    repoFolder: "Cursos_Extensivos/Cursos/Algebra",
    title: "Álgebra",
    modality: "extensivo",
    area: "Álgebra e Números",
    summary:
      "Teoria de grupos, em sua maioria finitos. Subgrupos, morfismos, teorema de Lagrange, quocientes e ações de grupo. Teoremas de Sylow e classificação dos grupos de ordem 60.",
    accent: "primary",
  },
  {
    slug: "analise",
    repoFolder: "Cursos_Extensivos/Cursos/Analise",
    title: "Análise",
    modality: "extensivo",
    area: "Análise e Cálculo",
    summary:
      "Fundamentos da análise real: construção dos números reais, supremo e completude, sequências, séries, limites e continuidade. A ênfase está em ler e elaborar demonstrações. É provavelmente o primeiro contato do aluno com rigor matemático em nível de graduação.",
    accent: "secondary",
  },
  {
    slug: "calculo-com-probabilidade",
    repoFolder: "Cursos_Extensivos/Cursos/Calculo_com_Probabilidade",
    title: "Probabilidade e Cálculo",
    modality: "extensivo",
    area: "Combinatória e Probabilidade",
    summary:
      "Introdução formal à probabilidade e à combinatória, até o Teorema Central do Limite. Os conceitos de cálculo são apresentados conforme o estudo exige.",
    accent: "computacao",
  },

  // Minicursos (19)
  {
    slug: "aritmetica-modular",
    repoFolder: "Minicursos/Cursos/Aritmetica_Modular",
    title: "Aritmética Modular",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Congruências aplicadas a problemas de divisibilidade, restos e equações em inteiros. Teoremas de Fermat, Euler e Wilson e Teorema Chinês dos Restos.",
    accent: "primary",
  },
  {
    slug: "combinatoria",
    repoFolder: "Minicursos/Cursos/Combinatoria",
    title: "Combinatória",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Técnicas de contagem, bijeções, invariantes e argumentos combinatórios, aplicados a problemas sobre estruturas discretas.",
    accent: "dados",
  },
  {
    slug: "corpos-e-polinomios",
    repoFolder: "Minicursos/Cursos/Corpos_Polinomios",
    title: "Corpos e Polinômios",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Introdução às propriedades algébricas dos polinômios, à irredutibilidade e às extensões de corpos.",
    accent: "primary",
  },
  {
    slug: "diferenciabilidade",
    repoFolder: "Minicursos/Cursos/Diferenciabilidade",
    title: "Diferenciabilidade",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "A derivada como taxa de variação e sua definição com épsilon e delta. Regras do produto e da cadeia. Teorema do Valor Médio.",
    accent: "secondary",
  },
  {
    slug: "estatistica",
    repoFolder: "Minicursos/Cursos/Estatistica",
    title: "Estatística",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Leis dos grandes números e Teorema Central do Limite, com seu significado e sua importância. Probabilidade contínua e aplicações em Estatística.",
    accent: "dados",
  },
  {
    slug: "geometria-analitica",
    repoFolder: "Minicursos/Cursos/Geometria_Analitica",
    title: "Geometria Analítica",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Vetores, retas, cônicas e transformações no plano e no espaço, e a ligação desses temas com a álgebra linear.",
    accent: "computacao",
  },
  {
    slug: "geometria-euclidiana",
    repoFolder: "Minicursos/Cursos/Geometria_Euclidiana",
    title: "Geometria Euclidiana",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Introdução ao método axiomático: os 5 postulados de Euclides e sua história. Retas paralelas, congruência de triângulos e construções geométricas.",
    accent: "computacao",
  },
  {
    slug: "geometria-nao-euclidiana",
    repoFolder: "Minicursos/Cursos/Geometria_Nao_Euclidiana",
    title: "Geometria Não Euclidiana",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Geometria não euclidiana em ordem histórica, das tentativas de provar o 5º postulado à geometria hiperbólica. Retas paralelas, disco de Poincaré e soma dos ângulos de um triângulo.",
    accent: "fisica",
  },
  {
    slug: "grupos-e-simetria",
    repoFolder: "Minicursos/Cursos/Grupos_Simetria",
    title: "Grupos e Simetria",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Simetrias de figuras geométricas e introdução às propriedades fundamentais dos grupos.",
    accent: "primary",
  },
  {
    slug: "integral",
    repoFolder: "Minicursos/Cursos/Integral",
    title: "Integral",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "A integral como área sob a curva e como processo inverso da derivação. Linearidade, integração por partes e substituição de variáveis. Teorema Fundamental do Cálculo.",
    accent: "secondary",
  },
  {
    slug: "introducao-as-provas-matematicas",
    repoFolder: "Minicursos/Cursos/Introducao_Provas_Matematicas",
    title: "Introdução às Provas Matemáticas",
    modality: "minicurso",
    area: "Fundamentos",
    summary:
      "A lógica das demonstrações, a partir da matemática do ensino básico. Prova direta, por contradição, por contrapositiva e por indução. Contraexemplo, construção, existência e unicidade.",
    accent: "computacao",
  },
  {
    slug: "limites-e-funcoes",
    repoFolder: "Minicursos/Cursos/Limites_Funcoes",
    title: "Limites e Funções",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "O conceito de limite de funções, com propriedades e exemplos. É a base dos minicursos seguintes, de Diferenciabilidade e de Integral, e dos demais tópicos de cálculo.",
    accent: "secondary",
  },
  {
    slug: "numeros-complexos",
    repoFolder: "Minicursos/Cursos/Numeros_Complexos",
    title: "Números Complexos",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Construção algébrica e geométrica dos números complexos. Forma trigonométrica, potenciação, radiciação e raízes da unidade, com interpretação geométrica. Problemas de nível olímpico.",
    accent: "primary",
  },
  {
    slug: "planos-projetivos-finitos",
    repoFolder: "Minicursos/Cursos/Planos_Projetivos_Finitos",
    title: "Planos Projetivos Finitos",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Planos projetivos finitos, dos problemas de Euler e Kirkman às provas assistidas por computador. Conexões com teoria dos números, álgebra, combinatória e códigos corretores de erros.",
    accent: "fisica",
  },
  {
    slug: "probabilidade",
    repoFolder: "Minicursos/Cursos/Probabilidade",
    title: "Probabilidade",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Probabilidade em nível de graduação, a partir do caso discreto. O contato com provas matemáticas aumenta ao longo do curso, e a última aula é uma introdução à probabilidade contínua.",
    accent: "dados",
  },
  {
    slug: "probabilidade-e-martingais",
    repoFolder: "Minicursos/Cursos/Probabilidade_Martingais",
    title: "Probabilidade e Martingais",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Processos estocásticos discretos, esperança condicional e noções iniciais de jogos justos e martingais.",
    accent: "dados",
  },
  {
    slug: "sequencias-e-series",
    repoFolder: "Minicursos/Cursos/Sequencias_Series",
    title: "Sequências e Séries",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Sequências de números reais e definição rigorosa de convergência. Propriedades das sequências convergentes. Séries convergentes e divergentes e testes de convergência.",
    accent: "secondary",
  },
  {
    slug: "teoria-dos-numeros",
    repoFolder: "Minicursos/Cursos/Teoria_Numeros",
    title: "Teoria dos Números",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Os números inteiros pela linguagem das congruências. Ordem multiplicativa, resíduos quadráticos e equações diofantinas. Análise de restos, fatoração e paridade em problemas olímpicos.",
    accent: "primary",
  },
  {
    slug: "trigonometria",
    repoFolder: "Minicursos/Cursos/Trigonometria",
    title: "Trigonometria",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Trigonometria no triângulo e no círculo trigonométrico. Identidades, fórmulas, equações trigonométricas e polinômios. Aplicações a problemas não rotineiros de olimpíadas de matemática.",
    accent: "computacao",
  },
];
