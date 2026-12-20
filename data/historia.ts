import type { HistoriaMarco, HistoriaNumero } from "@/types";

/*
 * Textos da seção "Nossa história" da página /sobre. Edite aqui: o componente
 * (components/Historia.tsx) só desenha o que estiver neste arquivo.
 *
 * Fontes de cada fato: ver o relatório 2026-12-19-historia-resultado.md.
 * Ciclos: piloto de 2025.2 a 2025.3 (confirmado pelo Theo em 19/12/2026),
 * 2026.1 e 2026.2 (pastas do Drive em docs/orientacoes-drive-nicholas.md).
 * Estudantes (contagem das listas das turmas em 19/12/2026, sem expor nomes):
 * piloto ~25, 2026.1 ~27, 2026.2 28; cerca de 70 estudantes diferentes no total. Números de estudantes e da equipe:
 * texto do LinkedIn aprovado pelo Theo (a conferir antes de publicar).
 */

export const HISTORIA_TITULO = "Nossa história";

export const HISTORIA_INTRODUCAO =
  "O Axioma nasceu da vontade de mostrar a quem ainda está na escola que a matemática vai muito além do currículo, e que ela pode ser bonita, desafiadora e abrir muitas portas. Em poucos meses, a ideia saiu do papel e virou aulas, materiais e uma equipe.";

export const HISTORIA_MARCOS: HistoriaMarco[] = [
  {
    id: "origem",
    quando: "Outubro de 2025",
    titulo: "A ideia vira projeto",
    texto:
      "Graduandos do IMPA Tech idealizam e estruturam o Projeto Axioma, com o acompanhamento de professores do IMPA e do IMPA Tech.",
    accent: "fisica",
  },
  {
    id: "ciclo-piloto",
    quando: "2025.2 a 2025.3",
    titulo: "O primeiro ciclo, o piloto",
    texto:
      "A primeira turma testa o formato: aulas gratuitas de matemática avançada, para estudantes do 9º ano do ensino fundamental ao 3º ano do ensino médio.",
    accent: "dados",
  },
  {
    id: "ciclo-2026-1",
    quando: "Ciclo 2026.1",
    titulo: "O projeto segue em frente",
    texto:
      "O projeto segue para o segundo ciclo, com cronograma de minicursos e regulamento próprios para as turmas.",
    accent: "computacao",
  },
  {
    id: "site",
    quando: "Abril de 2026",
    titulo: "O Axioma ganha um site",
    texto:
      "A primeira versão do site coloca o projeto na internet, para que estudantes, famílias e escolas conheçam o Axioma.",
    accent: "primary",
  },
  {
    id: "ciclo-2026-2",
    quando: "Ciclo 2026.2",
    titulo: "Quase trinta estudantes em sala",
    texto:
      "No terceiro ciclo, 28 estudantes frequentam as aulas de sábado no IMPA Tech, no Porto Maravalley, acompanhados de perto pelos monitores da graduação.",
    accent: "secondary",
  },
  {
    id: "plataforma",
    quando: "Dezembro de 2026",
    titulo: "Uma plataforma própria",
    texto:
      "Uma plataforma própria está sendo preparada para reunir inscrição e prova on-line, matrícula, presença por QR Code e área do aluno com notas e materiais, já para a seleção e as turmas do próximo ciclo.",
    accent: "fisica",
  },
  {
    id: "ciclo-2027-1",
    quando: "2027",
    titulo: "Ciclo 2027.1 e o curso de Cálculo com Probabilidade",
    texto:
      "O novo ciclo começa em março, com minicursos de março a julho e o curso longo de Cálculo com Probabilidade. A previsão é de 25 vagas nos minicursos e 10 em cada curso longo, além de vagas para quem retorna, e a meta é chegar a cerca de 60 estudantes.",
    accent: "primary",
    proximo: true,
  },
];

export const HISTORIA_FAZER_TITULO = "O que já fizemos";

export const HISTORIA_FAZER_INTRODUCAO =
  "Em três ciclos, o Axioma levou matemática de nível universitário a muitos jovens, sempre de graça e com aulas presenciais.";

export const HISTORIA_NUMEROS: HistoriaNumero[] = [
  {
    id: "estudantes",
    valor: "~70",
    rotulo: "estudantes atendidos",
    detalhe: "em três ciclos, contando cada um uma vez",
    accent: "primary",
  },
  {
    id: "ciclos",
    valor: "3",
    rotulo: "ciclos de aulas",
    detalhe: "o piloto (2025.2 a 2025.3), 2026.1 e 2026.2",
    accent: "dados",
  },
  {
    id: "equipe",
    valor: "~20",
    rotulo: "pessoas na equipe",
    detalhe: "graduandos e colaboradores",
    accent: "computacao",
  },
  {
    id: "cursos",
    valor: "22",
    rotulo: "cursos no catálogo",
    detalhe: "3 cursos longos e 19 minicursos",
    accent: "fisica",
  },
];

export const HISTORIA_CONQUISTAS: string[] = [
  "Aulas presenciais aos sábados no IMPA Tech, sem custo para os estudantes, com cursos como Análise e Probabilidade.",
  "Materiais autorais, como notas de aula e listas de exercícios, escritos pela equipe.",
  "Apresentações finais dos alunos dos minicursos e entrega de certificados ao fim de cada ciclo.",
  "Uma plataforma própria, em preparação, para inscrição, matrícula, presença e acompanhamento das turmas.",
];

export const HISTORIA_FECHAMENTO =
  "Cada ciclo ensina algo novo à equipe, e o próximo já está sendo preparado.";
