import type { HistoriaMarco, HistoriaNumero } from "@/types";

/*
 * Textos da seção "Nossa história" da página /sobre. Edite aqui: o componente
 * (components/Historia.tsx) só desenha o que estiver neste arquivo.
 *
 * Fontes de cada fato: ver o relatório 2026-12-19-historia-resultado.md.
 *
 * Fotos: cada marco tem um campo `imagem`. Para alocar uma foto, salve o arquivo
 * em public/images/historia/ (por exemplo piloto.jpg) e troque `src: null` por
 * `src: "/images/historia/piloto.jpg"`, ajustando `alt` e `legenda`. Fotos que
 * já estão no site: /images/galeria/ (ver config/media.ts).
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
      "Graduandos do IMPA Tech idealizam e estruturam o Projeto Axioma, com o acompanhamento de professores do IMPA e do IMPA Tech. A proposta é simples e ambiciosa: abrir as portas da faculdade aos sábados para que estudantes da escola conheçam a matemática que se estuda na universidade, de graça e em sala de aula.",
    accent: "fisica",
    imagem: {
      src: null,
      alt: "Foto a definir: o começo do projeto.",
      legenda: "A ideia vira projeto",
    },
  },
  {
    id: "ciclo-piloto",
    quando: "2025.2 a 2025.3",
    titulo: "O primeiro ciclo, o piloto",
    texto:
      "Cerca de 25 estudantes, do 8º ano do ensino fundamental ao 3º ano do ensino médio, participam da primeira turma. O piloto testa o formato de minicursos aos sábados, as listas de exercícios e a avaliação, e termina com apresentações dos alunos e entrega de certificados. Foi aqui que a equipe aprendeu o que funcionava e o que precisava mudar.",
    accent: "dados",
    imagem: {
      src: null,
      alt: "Foto a definir: a turma do piloto.",
      legenda: "O ciclo piloto",
    },
  },
  {
    id: "ciclo-2026-1",
    quando: "Ciclo 2026.1",
    titulo: "Chegam os cursos longos",
    texto:
      "O segundo ciclo reúne cerca de 27 estudantes e traz a novidade mais importante do projeto até então: os cursos longos. Além dos minicursos, um grupo passa um ano inteiro estudando um único tema com mais profundidade e rigor, com duas opções de tema, entre elas Álgebra Linear. O ciclo também ganha cronograma e regulamento próprios.",
    accent: "computacao",
    imagem: {
      src: null,
      alt: "Foto a definir: uma aula do Ciclo 2026.1.",
      legenda: "Os primeiros cursos longos",
    },
  },
  {
    id: "ciclo-2026-2",
    quando: "Ciclo 2026.2",
    titulo: "Quase trinta estudantes em sala",
    texto:
      "No terceiro ciclo, 28 estudantes frequentam as aulas de sábado no IMPA Tech, no Porto Maravalley, acompanhados de perto pelos monitores da graduação. A seleção passa a ter uma prova, os minicursos ganham testes ao longo do ciclo, e o encerramento reúne apresentações finais, uma cerimônia e a entrega de certificados.",
    accent: "secondary",
    imagem: {
      src: null,
      alt: "Foto a definir: a turma do Ciclo 2026.2.",
      legenda: "Quase trinta estudantes em sala",
    },
  },
  {
    id: "plataforma",
    quando: "Dezembro de 2026",
    titulo: "O site entra em uso",
    texto:
      "O site do Axioma já existia, mas é agora que ele está sendo implantado de verdade, como a plataforma do projeto. Ele reúne inscrição e prova on-line, matrícula, presença por QR Code e uma área do aluno com notas e materiais, já para a seleção e as turmas do próximo ciclo.",
    accent: "fisica",
    imagem: {
      src: null,
      alt: "Foto a definir: o site ou a equipe trabalhando nele.",
      legenda: "O site entra em uso",
    },
  },
  {
    id: "ciclo-2027-1",
    quando: "2027",
    titulo: "Um novo formato a partir do Ciclo 2027.1",
    texto:
      "Em 2027, o formato muda. Os minicursos dos dois ciclos do ano passam a ser pensados juntos: são independentes, mas quem fez o primeiro pode seguir no segundo com poucos temas repetidos. Os cursos longos passam a durar um ciclo, com três opções de tema e monitoria. A meta é chegar a cerca de 60 estudantes, com a seleção feita pela plataforma.",
    accent: "primary",
    proximo: true,
    imagem: {
      src: null,
      alt: "Foto a definir: imagem para o Ciclo 2027.1.",
      legenda: "O novo formato",
    },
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
  "Aulas presenciais aos sábados no IMPA Tech, sem custo para os estudantes, com temas que vão da geometria à probabilidade.",
  "Materiais autorais, como notas de aula e listas de exercícios, escritos pela equipe.",
  "Apresentações finais dos alunos dos minicursos e entrega de certificados ao fim de cada ciclo.",
  "Uma plataforma própria, em implantação, para inscrição, matrícula, presença e acompanhamento das turmas.",
];

export const HISTORIA_FECHAMENTO =
  "Cada ciclo ensina algo novo à equipe, e o próximo já está sendo preparado.";
