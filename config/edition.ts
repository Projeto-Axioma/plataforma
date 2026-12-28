import type { EditionConfig } from "@/types";

export const EDITION_CONFIG: EditionConfig = {
  editionLabel: "Ciclo 2027.1",
  registrationStatus: "em_breve",
  // \u00a0 é um espaço que não quebra a linha: mantém "a partir" junto.
  registrationBadge: "Inscrições 2027.1 a\u00a0partir de 7 de fevereiro",
  scheduleSummary:
    "Horário previsto para 2027.1 aos sábados, das 8h30 às 12h30.",
  vacanciesDetail:
    "Estão previstas 25 vagas nos minicursos e 10 em cada curso longo, além das vagas de reingresso. A Chamada 2027.1 confirmará as datas e as regras.",
  email: "extensao@impatech.edu.br",
  impaTechUrl: "https://impatech.edu.br",
  location: {
    institution: "IMPA Tech",
    campus: "Porto Maravalley",
    street: "Av. Prof. Pereira Reis, 76",
    neighborhood: "Santo Cristo",
    cityState: "Rio de Janeiro, RJ",
    mapsUrl:
      "https://www.google.com/maps/search/?api=1&query=Av.+Prof.+Pereira+Reis,+76,+Santo+Cristo,+Rio+de+Janeiro",
  },
  coordination: {
    orientation: "Profª Cilene Rodrigues",
    scientificConsultancy: "Prof. Vinicius Ramos",
  },
  copyrightYear: 2026,
};
