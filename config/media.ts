import type { MediaSlot, MediaSlotId } from "@/types";

export const MEDIA_SLOTS: MediaSlot[] = [
  {
    id: "hero",
    slotCode: "HERO_01",
    title: "Sábado de extensão no IMPA Tech",
    caption:
      "Espaço reservado para registro fotográfico dos encontros presenciais no Porto Maravalley.",
    alt: "Registro previsto dos estudantes e monitores do Projeto Axioma durante aula presencial no IMPA Tech.",
    src: null,
    targetPath: "public/images/galeria/hero-aula-presencial.jpg",
    driveFolder: "Fotos_Site/",
    accent: "primary",
  },
  {
    id: "about",
    slotCode: "SOBRE_01",
    title: "Mentoria e quadro coletivo",
    caption:
      "Espaço planejado para foto da equipe de graduandos e supervisão acadêmica em atividade.",
    alt: "Espaço reservado para fotografia da equipe docente e estudantes discutindo matemática no quadro.",
    src: null,
    targetPath: "public/images/galeria/sobre-mentoria-quadro.jpg",
    driveFolder: "Fotos_Site/",
    accent: "secondary",
  },
  {
    id: "carousel-1",
    slotCode: "DESTAQUE_01",
    title: "Aulas expositivas e resolução em grupo",
    caption:
      "Troca ativa entre estudantes do ensino médio e graduandos do IMPA Tech aos sábados.",
    alt: "Registro planejado de aula expositiva e discussão em grupo durante o Projeto Axioma.",
    src: null,
    targetPath: "public/images/galeria/destaque-aula-grupo.jpg",
    driveFolder: "Fotos_Site/",
    accent: "primary",
  },
  {
    id: "carousel-2",
    slotCode: "DESTAQUE_02",
    title: "Ambiente acadêmico no Porto Maravalley",
    caption:
      "Vivência prática dentro do ecossistema universitário de matemática, computação e ciência no Rio.",
    alt: "Registro planejado das instalações do IMPA Tech no Porto Maravalley recebendo alunos do projeto.",
    src: null,
    targetPath: "public/images/galeria/destaque-campus-maravalley.jpg",
    driveFolder: "Fotos_Site/",
    accent: "computacao",
  },
  {
    id: "carousel-3",
    slotCode: "DESTAQUE_03",
    title: "Seminários e encerramento de ciclo",
    caption:
      "Apresentações finais de minicursos e celebração da trajetória ao longo do semestre.",
    alt: "Registro planejado de apresentações e encerramento de turma do Projeto Axioma.",
    src: null,
    targetPath: "public/images/galeria/destaque-apresentacoes.jpg",
    driveFolder: "Fotos_Site/",
    accent: "dados",
  },
  {
    id: "gallery-1",
    slotCode: "GALERIA_01",
    title: "Abertura de semestre e acolhimento",
    caption: "Primeiro encontro com apresentação das trilhas e equipe.",
    alt: "Registro planejado de abertura do semestre do Projeto Axioma.",
    src: null,
    targetPath: "public/images/galeria/galeria-01-abertura.jpg",
    driveFolder: "Fotos_Site/",
    accent: "primary",
  },
  {
    id: "gallery-2",
    slotCode: "GALERIA_02",
    title: "Monitoria e listas de exercícios",
    caption: "Acompanhamento próximo na construção de demonstrações.",
    alt: "Registro planejado de monitoria e estudo em mesa no Projeto Axioma.",
    src: null,
    targetPath: "public/images/galeria/galeria-02-monitoria.jpg",
    driveFolder: "Fotos_Site/",
    accent: "secondary",
  },
  {
    id: "gallery-3",
    slotCode: "GALERIA_03",
    title: "Oficinas e testes dos minicursos",
    caption: "Desenvolvimento de autonomia e rigor científico.",
    alt: "Registro planejado de oficinas de resolução de problemas.",
    src: null,
    targetPath: "public/images/galeria/galeria-03-oficinas.jpg",
    driveFolder: "Fotos_Site/",
    accent: "dados",
  },
  {
    id: "gallery-4",
    slotCode: "GALERIA_04",
    title: "Certificação e integração acadêmica",
    caption: "Conclusão das turmas extensivas e minicursos no campus.",
    alt: "Registro planejado de entrega de certificados do Projeto Axioma.",
    src: null,
    targetPath: "public/images/galeria/galeria-04-certificacao.jpg",
    driveFolder: "Fotos_Site/",
    accent: "fisica",
  },
];

export const MEDIA_SLOTS_BY_ID: Record<MediaSlotId, MediaSlot> =
  Object.fromEntries(
    MEDIA_SLOTS.map((slot) => [slot.id, slot]),
  ) as Record<MediaSlotId, MediaSlot>;
