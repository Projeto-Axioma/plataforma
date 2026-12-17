import type { CourseItem } from "@/types";

export const COURSES_CATALOG: CourseItem[] = [
  // Cursos Extensivos (3)
  {
    slug: "algebra",
    repoFolder: "Cursos_Extensivos/Cursos/Algebra",
    title: "Álgebra",
    modality: "extensivo",
    area: "Álgebra e Números",
    summary:
      "Construção progressiva de estruturas algébricas, equações polinomiais e raciocínio abstrato para além do ensino médio.",
    accent: "primary",
  },
  {
    slug: "analise",
    repoFolder: "Cursos_Extensivos/Cursos/Analise",
    title: "Análise",
    modality: "extensivo",
    area: "Análise e Cálculo",
    summary:
      "Introdução rigorosa aos números reais, sequências, limites e continuidade com foco em demonstrações formais.",
    accent: "secondary",
  },
  {
    slug: "calculo-com-probabilidade",
    repoFolder: "Cursos_Extensivos/Cursos/Calculo_com_Probabilidade",
    title: "Cálculo com Probabilidade",
    modality: "extensivo",
    area: "Combinatória e Probabilidade",
    summary:
      "Introdução formal à probabilidade e combinatória até o Teorema Central do Limite, introduzindo conceitos de cálculo conforme o estudo exige.",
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
      "Congruências, classes residuais e aplicações fundamentais da aritmética em problemas clássicos e criptografia.",
    accent: "primary",
  },
  {
    slug: "combinatoria",
    repoFolder: "Minicursos/Cursos/Combinatoria",
    title: "Combinatória",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Técnicas de contagem, bijeções, invariantes e argumentos combinatórios aplicados a estruturas discretas.",
    accent: "dados",
  },
  {
    slug: "corpos-e-polinomios",
    repoFolder: "Minicursos/Cursos/Corpos_Polinomios",
    title: "Corpos e Polinômios",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Propriedades algébricas de polinômios, irredutibilidade e extensões de corpos em uma abordagem introdutória.",
    accent: "primary",
  },
  {
    slug: "diferenciabilidade",
    repoFolder: "Minicursos/Cursos/Diferenciabilidade",
    title: "Diferenciabilidade",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Derivadas sob o ponto de vista rigoroso: taxas de variação, teoremas do valor médio e comportamento local de funções.",
    accent: "secondary",
  },
  {
    slug: "estatistica",
    repoFolder: "Minicursos/Cursos/Estatistica",
    title: "Estatística",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Modelagem de dados, medidas de tendência e dispersão, inferência inicial e interpretação crítica de experimentos.",
    accent: "dados",
  },
  {
    slug: "geometria-analitica",
    repoFolder: "Minicursos/Cursos/Geometria_Analitica",
    title: "Geometria Analítica",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Vetores, retas, cônicas e transformações no plano e no espaço conectando geometria e álgebra linear.",
    accent: "computacao",
  },
  {
    slug: "geometria-euclidiana",
    repoFolder: "Minicursos/Cursos/Geometria_Euclidiana",
    title: "Geometria Euclidiana",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Sistema axiomático clássico de Euclides, construções com régua e compasso e teoremas centrais da geometria plana.",
    accent: "computacao",
  },
  {
    slug: "geometria-nao-euclidiana",
    repoFolder: "Minicursos/Cursos/Geometria_Nao_Euclidiana",
    title: "Geometria Não Euclidiana",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Exploração de modelos esféricos e hiperbólicos a partir da negação do quinto postulado de Euclides.",
    accent: "fisica",
  },
  {
    slug: "grupos-e-simetria",
    repoFolder: "Minicursos/Cursos/Grupos_Simetria",
    title: "Grupos e Simetria",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Linguagem matemática das simetrias geométricas e introdução às propriedades fundamentais da teoria de grupos.",
    accent: "primary",
  },
  {
    slug: "integral",
    repoFolder: "Minicursos/Cursos/Integral",
    title: "Integral",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Somas de Riemann, propriedades da integral definida e conexão com o Teorema Fundamental do Cálculo.",
    accent: "secondary",
  },
  {
    slug: "introducao-as-provas-matematicas",
    repoFolder: "Minicursos/Cursos/Introducao_Provas_Matematicas",
    title: "Introdução às Provas Matemáticas",
    modality: "minicurso",
    area: "Fundamentos",
    summary:
      "Lógica proposicional, quantificadores, indução matemática, prova direta, contrapositiva e redução ao absurdo.",
    accent: "computacao",
  },
  {
    slug: "limites-e-funcoes",
    repoFolder: "Minicursos/Cursos/Limites_Funcoes",
    title: "Limites e Funções",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Definição formal por épsilon e delta, limites laterais, continuidade e comportamento assintótico.",
    accent: "secondary",
  },
  {
    slug: "numeros-complexos",
    repoFolder: "Minicursos/Cursos/Numeros_Complexos",
    title: "Números Complexos",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Interpretação geométrica no plano complexo, forma polar, fórmula de De Moivre e raízes da unidade.",
    accent: "primary",
  },
  {
    slug: "planos-projetivos-finitos",
    repoFolder: "Minicursos/Cursos/Planos_Projetivos_Finitos",
    title: "Planos Projetivos Finitos",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Incidência finita, dualidade ponto-reta e estruturas combinatórias em geometrias projetivas discretas.",
    accent: "fisica",
  },
  {
    slug: "probabilidade",
    repoFolder: "Minicursos/Cursos/Probabilidade",
    title: "Probabilidade",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Espaços amostrais, probabilidade condicional, independência, variáveis aleatórias e esperança matemática.",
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
      "Convergência de sequências numéricas, critérios de comparação, razão e introdução às séries infinitas.",
    accent: "secondary",
  },
  {
    slug: "teoria-dos-numeros",
    repoFolder: "Minicursos/Cursos/Teoria_Numeros",
    title: "Teoria dos Números",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Divisibilidade, algoritmo de Euclides, números primos, teorema fundamental da aritmética e equações diofantinas.",
    accent: "primary",
  },
  {
    slug: "trigonometria",
    repoFolder: "Minicursos/Cursos/Trigonometria",
    title: "Trigonometria",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Funções trigonométricas no círculo unitário, identidades avançadas e aplicações analíticas e geométricas.",
    accent: "computacao",
  },
];
