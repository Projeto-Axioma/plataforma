import { COURSES_CATALOG } from "@/data/courses";
import type { CourseCatalogResult } from "@/types";

export function getCourseCatalog(): CourseCatalogResult {
  return {
    courses: COURSES_CATALOG,
    source: "static",
    repoName: "Projeto-Axioma/aulas",
    syncRequirements: [
      {
        id: "github-token",
        label: "Token de leitura do repositório privado",
        detail:
          "Configurar GITHUB_AULAS_TOKEN em .env.local com permissão de leitura em Projeto-Axioma/aulas.",
      },
      {
        id: "syllabi-approval",
        label: "Aprovação das ementas públicas",
        detail:
          "Validar com a coordenação (Theo) quais READMEs e ementas de Cursos_Extensivos e Minicursos podem ser sincronizados automaticamente na vitrine pública.",
      },
    ],
  };
}
