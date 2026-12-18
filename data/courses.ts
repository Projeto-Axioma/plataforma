import type { CourseItem } from "@/types";

/*
 * `abstraction` (0 a 10) e `abstractionNote`: quão abstrato (10) ou aplicado (0)
 * é cada curso, em comparação com os outros. Todos os cursos são teóricos; a
 * escala só diferencia entre eles.
 *
 * ORIGEM DAS NOTAS (para conferência): o repositório Projeto-Axioma/aulas não
 * tem texto sobre abstração ou aplicação. Os READMEs só trazem objetivo,
 * ementa e referências, então TODAS as 22 notas foram escritas por Claude (a conferir), a
 * partir do objetivo/ementa do README quando existe. Nenhuma veio do repo.
 * Sem README descritivo ("A definir"): combinatoria, corpos-e-polinomios,
 * geometria-analitica, grupos-e-simetria, probabilidade-e-martingais.
 * Sem pasta no repo: calculo-com-probabilidade. Para esses seis, a nota se
 * baseia só no `summary` abaixo.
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
      "Estuda teoria de grupos, em sua maioria finitos: subgrupos, morfismos, teorema de Lagrange, quocientes, ações de grupo, teoremas de Sylow e a classificação dos grupos de ordem 60.",
    accent: "primary",
    abstraction: 10,
    abstractionNote:
      "Treina o aluno a ver a mesma estrutura em objetos diferentes. É dos cursos mais abstratos: usa propriedades universais e diagramas comutativos, e os exemplos concretos servem para tornar a teoria compreensível.",
  },
  {
    slug: "analise",
    repoFolder: "Cursos_Extensivos/Cursos/Analise",
    title: "Análise",
    modality: "extensivo",
    area: "Análise e Cálculo",
    summary:
      "Estuda os fundamentos da análise real: construção dos números reais, supremo e completude, sequências, séries, limites e continuidade, com ênfase em ler e elaborar demonstrações rigorosas.",
    accent: "secondary",
    abstraction: 9,
    abstractionNote:
      "Ensina a justificar cada passo, até o que parece óbvio, construindo os números reais do zero. É muito abstrato: o foco são demonstrações sobre limites e continuidade, base de grande parte da matemática posterior.",
  },
  {
    slug: "calculo-com-probabilidade",
    repoFolder: "Cursos_Extensivos/Cursos/Calculo_com_Probabilidade",
    title: "Cálculo com Probabilidade",
    modality: "extensivo",
    area: "Combinatória e Probabilidade",
    summary:
      "Estuda probabilidade e combinatória de forma introdutória e formal, até o Teorema Central do Limite, com conceitos de cálculo apresentados conforme o estudo exige.",
    accent: "computacao",
    abstraction: 6,
    abstractionNote:
      "Une cálculo e probabilidade e mostra para que serve cada conceito. Fica no meio da escala: as provas são formais, mas o tema parte de situações concretas de acaso até o Teorema Central do Limite.",
  },

  // Minicursos (19)
  {
    slug: "aritmetica-modular",
    repoFolder: "Minicursos/Cursos/Aritmetica_Modular",
    title: "Aritmética Modular",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Estuda a linguagem das congruências aplicada a problemas de divisibilidade, restos e equações em inteiros, com os teoremas de Fermat, Euler, Wilson e o Teorema Chinês dos Restos.",
    accent: "primary",
    abstraction: 7,
    abstractionNote:
      "Dá o primeiro contato com a linguagem das congruências, que organiza muitos problemas com inteiros. Fica um pouco acima do meio: os teoremas são demonstrados, mas servem sobretudo para resolver problemas de restos e divisibilidade.",
  },
  {
    slug: "combinatoria",
    repoFolder: "Minicursos/Cursos/Combinatoria",
    title: "Combinatória",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Estuda técnicas de contagem, bijeções, invariantes e argumentos combinatórios, aplicados à resolução de problemas sobre estruturas discretas, em uma abordagem introdutória ao tema.",
    accent: "dados",
    abstraction: 5,
    abstractionNote:
      "Desenvolve a criatividade em argumentos de contagem, com poucas ferramentas e muita ideia. Fica no meio da escala: parte de problemas concretos e discretos, e a abstração aparece nas bijeções e nos invariantes.",
  },
  {
    slug: "corpos-e-polinomios",
    repoFolder: "Minicursos/Cursos/Corpos_Polinomios",
    title: "Corpos e Polinômios",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Estuda propriedades algébricas de polinômios, irredutibilidade e extensões de corpos, em uma abordagem introdutória que conecta a teoria de corpos ao estudo dos polinômios.",
    accent: "primary",
    abstraction: 9,
    abstractionNote:
      "Mostra como polinômios e corpos se explicam um ao outro e prepara o terreno para a álgebra mais avançada. É muito abstrato: trata de irredutibilidade e extensões de corpos, sem apoio em contas numéricas.",
  },
  {
    slug: "diferenciabilidade",
    repoFolder: "Minicursos/Cursos/Diferenciabilidade",
    title: "Diferenciabilidade",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Estuda a derivada de funções reais como taxa de variação, formalizada com épsilon e delta, e suas propriedades: regras do produto e da cadeia, Teorema do Valor Médio.",
    accent: "secondary",
    abstraction: 7,
    abstractionNote:
      "Revisita a derivada, vista como taxa de variação, com a precisão de épsilon e delta. Fica um pouco acima do meio: a ideia nasce de velocidade e máximos, mas o curso formaliza e demonstra.",
  },
  {
    slug: "estatistica",
    repoFolder: "Minicursos/Cursos/Estatistica",
    title: "Estatística",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Estuda o Teorema Central do Limite e as leis dos grandes números, com seu significado e importância, além de probabilidade contínua e suas aplicações em Estatística.",
    accent: "dados",
    abstraction: 3,
    abstractionNote:
      "Mostra por que amostras permitem conclusões confiáveis, graças ao Teorema Central do Limite e às leis dos grandes números. É dos mais aplicados: as provas são resumidas e o foco está no significado.",
  },
  {
    slug: "geometria-analitica",
    repoFolder: "Minicursos/Cursos/Geometria_Analitica",
    title: "Geometria Analítica",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Estuda vetores, retas, cônicas e transformações no plano e no espaço, conectando geometria e álgebra linear em uma abordagem introdutória ao tema.",
    accent: "computacao",
    abstraction: 4,
    abstractionNote:
      "Traduz figuras em equações e equações em figuras, ferramenta usada em toda a matemática e na física. É mais aplicada: privilegia o cálculo com coordenadas e vetores, e a álgebra linear entra como instrumento.",
  },
  {
    slug: "geometria-euclidiana",
    repoFolder: "Minicursos/Cursos/Geometria_Euclidiana",
    title: "Geometria Euclidiana",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Estuda a geometria por uma abordagem axiomática e histórica, a partir dos 5 postulados de Euclides, de retas paralelas, congruência de triângulos e construções geométricas.",
    accent: "computacao",
    abstraction: 7,
    abstractionNote:
      "Mostra como uma geometria inteira nasce de poucos postulados e treina a intuição com construções geométricas. É um pouco abstrata: parte do método axiomático, mas as construções mantêm o curso concreto.",
  },
  {
    slug: "geometria-nao-euclidiana",
    repoFolder: "Minicursos/Cursos/Geometria_Nao_Euclidiana",
    title: "Geometria Não Euclidiana",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Estuda a geometria não euclidiana de forma histórica, com ênfase na hiperbólica: tentativas de provar o 5º postulado, paralelas, disco de Poincaré e soma dos ângulos de triângulos.",
    accent: "fisica",
    abstraction: 9,
    abstractionNote:
      "Faz ver que o 5º postulado não decorre dos outros e que há geometrias consistentes além da nossa intuição. É muito abstrata: raciocina a partir de axiomas e de modelos como o disco de Poincaré.",
  },
  {
    slug: "grupos-e-simetria",
    repoFolder: "Minicursos/Cursos/Grupos_Simetria",
    title: "Grupos e Simetria",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Estuda a linguagem matemática das simetrias geométricas e introduz as propriedades fundamentais da teoria de grupos, em uma abordagem introdutória ao tema.",
    accent: "primary",
    abstraction: 8,
    abstractionNote:
      "Apresenta a teoria de grupos pelo caminho das simetrias de figuras, que se enxergam e se contam. É bastante abstrato, mas menos que Álgebra: os exemplos geométricos servem de apoio à definição formal.",
  },
  {
    slug: "integral",
    repoFolder: "Minicursos/Cursos/Integral",
    title: "Integral",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Estuda a integral como processo inverso da derivação e como área sob a curva, com linearidade, integração por partes, substituição de variáveis e o Teorema Fundamental do Cálculo.",
    accent: "secondary",
    abstraction: 5,
    abstractionNote:
      "Mostra como medir áreas e como derivar e integrar se desfazem, no Teorema Fundamental do Cálculo. Fica no meio: as propriedades são provadas, mas o curso também calcula integrais e usa exemplos da física.",
  },
  {
    slug: "introducao-as-provas-matematicas",
    repoFolder: "Minicursos/Cursos/Introducao_Provas_Matematicas",
    title: "Introdução às Provas Matemáticas",
    modality: "minicurso",
    area: "Fundamentos",
    summary:
      "Estuda a lógica das demonstrações a partir da matemática do ensino básico: provas direta, por contradição, contrapositiva, por indução, contraexemplo, construção, existência e unicidade.",
    accent: "computacao",
    abstraction: 8,
    abstractionNote:
      "Ensina a linguagem comum a todos os outros cursos: como convencer alguém, só com lógica, de que algo é verdade. É bastante abstrato no método, embora use apenas a matemática do ensino básico como matéria-prima.",
  },
  {
    slug: "limites-e-funcoes",
    repoFolder: "Minicursos/Cursos/Limites_Funcoes",
    title: "Limites e Funções",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Estuda o conceito de limite de funções, suas propriedades e exemplos, como base para os cursos seguintes de diferenciabilidade, integrais e demais tópicos relacionados ao cálculo.",
    accent: "secondary",
    abstraction: 7,
    abstractionNote:
      "Dá a base de limites para derivadas e integrais e acostuma o aluno ao pensamento por aproximação. Fica um pouco acima do meio: o conceito é rigoroso, mas os exemplos são funções que se desenham.",
  },
  {
    slug: "numeros-complexos",
    repoFolder: "Minicursos/Cursos/Numeros_Complexos",
    title: "Números Complexos",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Estuda a construção algébrica e geométrica dos números complexos: forma trigonométrica, potenciação, radiciação e raízes da unidade, com interpretações geométricas e problemas de nível olímpico.",
    accent: "primary",
    abstraction: 5,
    abstractionNote:
      "Mostra que um número criado para resolver equações também descreve rotações e figuras no plano. Fica no meio: constrói o conceito, mas dedica boa parte do tempo a aplicações geométricas e a problemas de olimpíada.",
  },
  {
    slug: "planos-projetivos-finitos",
    repoFolder: "Minicursos/Cursos/Planos_Projetivos_Finitos",
    title: "Planos Projetivos Finitos",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Estuda planos projetivos finitos, dos problemas de Euler e Kirkman às provas assistidas por computador, e conexões com teoria dos números, álgebra, combinatória e códigos corretores de erros.",
    accent: "fisica",
    abstraction: 9,
    abstractionNote:
      "Mostra como poucos axiomas geram uma estrutura ligada a códigos, jogos e computação. É muito abstrato: o objeto é puramente axiomático, e as aplicações, como os códigos corretores e o jogo Dobble, são desdobramentos.",
  },
  {
    slug: "probabilidade",
    repoFolder: "Minicursos/Cursos/Probabilidade",
    title: "Probabilidade",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Estuda probabilidade em nível de graduação, começando pelo caso discreto, com contato crescente com provas matemáticas e uma introdução à probabilidade contínua na última aula.",
    accent: "dados",
    abstraction: 5,
    abstractionNote:
      "Dá um conhecimento sólido de probabilidade e o primeiro contato com provas formais. Fica no meio: o tema nasce de acaso e jogos, mas o curso tem nível de graduação e demonstra os resultados.",
  },
  {
    slug: "probabilidade-e-martingais",
    repoFolder: "Minicursos/Cursos/Probabilidade_Martingais",
    title: "Probabilidade e Martingais",
    modality: "minicurso",
    area: "Combinatória e Probabilidade",
    summary:
      "Estuda processos estocásticos discretos, esperança condicional e as noções iniciais de jogos justos e martingais, em uma abordagem introdutória a esse ramo da probabilidade.",
    accent: "dados",
    abstraction: 7,
    abstractionNote:
      "Introduz modelos de processos que evoluem ao acaso, como apostas repetidas ao longo do tempo. Fica acima do meio: a intuição de jogo justo ajuda, mas o curso usa a esperança condicional, noção bastante abstrata.",
  },
  {
    slug: "sequencias-e-series",
    repoFolder: "Minicursos/Cursos/Sequencias_Series",
    title: "Sequências e Séries",
    modality: "minicurso",
    area: "Análise e Cálculo",
    summary:
      "Estuda sequências de números reais e a definição rigorosa de convergência, propriedades de sequências convergentes, séries convergentes e divergentes e testes de convergência de séries.",
    accent: "secondary",
    abstraction: 8,
    abstractionNote:
      "Dá o primeiro contato com a definição rigorosa de convergência, ideia central da análise. É bastante abstrato: trabalha com a definição formal e prova propriedades, em vez de só calcular limites e somas.",
  },
  {
    slug: "teoria-dos-numeros",
    repoFolder: "Minicursos/Cursos/Teoria_Numeros",
    title: "Teoria dos Números",
    modality: "minicurso",
    area: "Álgebra e Números",
    summary:
      "Estuda os números inteiros pela linguagem das congruências: ordem multiplicativa, resíduos quadráticos e equações diofantinas, com análise de restos, fatoração e paridade em problemas olímpicos.",
    accent: "primary",
    abstraction: 8,
    abstractionNote:
      "Faz ver estrutura e padrões nos inteiros, como ordem multiplicativa e resíduos quadráticos, e treina a escolher estratégias de prova. É bastante abstrato, embora cada resultado seja testado em problemas olímpicos.",
  },
  {
    slug: "trigonometria",
    repoFolder: "Minicursos/Cursos/Trigonometria",
    title: "Trigonometria",
    modality: "minicurso",
    area: "Geometria",
    summary:
      "Estuda trigonometria no triângulo, círculo trigonométrico, identidades e fórmulas, equações trigonométricas e polinômios, com aplicações a problemas não rotineiros de olimpíadas de matemática.",
    accent: "computacao",
    abstraction: 4,
    abstractionNote:
      "Reúne ferramentas que ligam ângulos, medidas e círculos, úteis em geometria, física e olimpíadas. É mais aplicada: privilegia identidades e técnicas para resolver problemas, mais do que construir uma teoria nova.",
  },
];
