import type { MediaSlot, MediaSlotId } from "@/types";

export const MEDIA_SLOTS: MediaSlot[] = [
  {
    id: "hero",
    slotCode: "HERO_01",
    title: "Aula de Probabilidade no campus do IMPA Tech",
    caption:
      "Encontros presenciais aos sábados conectam jovens, do 8º ano do fundamental ao 3º ano do médio, à matemática superior.",
    alt: "Professor apresentando conceitos de probabilidade no quadro durante aula presencial do Projeto Axioma no IMPA Tech.",
    src: "/images/galeria/hero-aula-presencial.jpg",
    targetPath: "public/images/galeria/hero-aula-presencial.jpg",
    driveFolder: "Fotos_Site/",
    accent: "primary",
  },
  {
    id: "about",
    slotCode: "SOBRE_01",
    title: "Equipe do Projeto Axioma — Ciclo 2026.2",
    caption:
      "Graduandos e colaboradores do IMPA Tech que organizam e ministram as atividades do projeto.",
    alt: "Foto em grupo da equipe do Projeto Axioma na sala de aula do IMPA Tech durante o ciclo 2026.2.",
    src: "/images/galeria/sobre-equipe-2026-2.jpg",
    targetPath: "public/images/galeria/sobre-equipe-2026-2.jpg",
    driveFolder: "Fotos_Site/",
    accent: "secondary",
  },
  {
    id: "carousel-1",
    slotCode: "DESTAQUE_01",
    title: "Aulas expositivas e resolução em grupo",
    caption:
      "Discussão direta no quadro com turmas presenciais aos sábados.",
    alt: "Estudantes acompanhando aula expositiva de probabilidade e discutindo exercícios em sala.",
    src: "/images/galeria/destaque-aula-grupo.jpg",
    targetPath: "public/images/galeria/destaque-aula-grupo.jpg",
    driveFolder: "Fotos_Site/",
    accent: "primary",
  },
  {
    id: "carousel-2",
    slotCode: "DESTAQUE_02",
    title: "Pátio central do IMPA Tech no Porto Maravalley",
    caption:
      "Área aberta que integra salas de aula, laboratórios e convivência universitária no Rio de Janeiro.",
    alt: "Vista panorâmica do pátio central aberto do campus IMPA Tech no Porto Maravalley.",
    src: "/images/galeria/destaque-patio-impatech.jpg",
    targetPath: "public/images/galeria/destaque-patio-impatech.jpg",
    driveFolder: "Fotos_Site/",
    accent: "computacao",
  },
  {
    id: "carousel-3",
    slotCode: "DESTAQUE_03",
    title: "Seminários e encerramento de ciclo",
    caption:
      "Apresentações finais de alunos dos minicursos e troca com colegas e docentes.",
    alt: "Estudante apresentando trabalho matemático no quadro durante encerramento de minicurso.",
    src: "/images/galeria/destaque-apresentacoes.jpg",
    targetPath: "public/images/galeria/destaque-apresentacoes.jpg",
    driveFolder: "Fotos_Site/",
    accent: "dados",
  },
  {
    id: "gallery-1",
    slotCode: "GALERIA_01",
    title: "Turma reunida após apresentações finais",
    caption: "Registro coletivo ao término das atividades em sala.",
    alt: "Estudantes e docentes reunidos após as apresentações finais de turma do Projeto Axioma.",
    src: null, // Retirada em 20/12/2026: estudantes identificáveis; volta quando houver autorização de imagem válida.
    targetPath: "public/images/galeria/galeria-01-turma.jpg",
    driveFolder: "Fotos_Site/",
    accent: "primary",
  },
  {
    id: "gallery-2",
    slotCode: "GALERIA_02",
    title: "Aula de Análise sobre propriedades da integral",
    caption: "Desenvolvimento passo a passo de demonstrações em sala.",
    alt: "Docente escrevendo demonstrações de Análise no quadro branco.",
    src: "/images/galeria/galeria-02-analise.jpg",
    targetPath: "public/images/galeria/galeria-02-analise.jpg",
    driveFolder: "Fotos_Site/",
    accent: "secondary",
  },
  {
    id: "gallery-3",
    slotCode: "GALERIA_03",
    title: "Aula de Análise sobre partições e somas de Riemann",
    caption: "Diálogo constante entre turma e monitores.",
    alt: "Registro panorâmico de aula presencial de Análise no Projeto Axioma.",
    src: "/images/galeria/galeria-03-aula-analise.jpg",
    targetPath: "public/images/galeria/galeria-03-aula-analise.jpg",
    driveFolder: "Fotos_Site/",
    accent: "dados",
  },
  {
    id: "gallery-4",
    slotCode: "GALERIA_04",
    title: "Entrega de certificados de participação",
    caption: "Celebração dos estudantes concluintes ao fim do ciclo.",
    alt: "Momento de entrega de certificados aos estudantes participantes do Projeto Axioma.",
    src: null, // Retirada em 20/12/2026: estudantes identificáveis; volta quando houver autorização de imagem válida.
    targetPath: "public/images/galeria/galeria-04-certificacao.jpg",
    driveFolder: "Fotos_Site/",
    accent: "fisica",
  },
];

export const MEDIA_SLOTS_BY_ID: Record<MediaSlotId, MediaSlot> =
  Object.fromEntries(
    MEDIA_SLOTS.map((slot) => [slot.id, slot]),
  ) as Record<MediaSlotId, MediaSlot>;
