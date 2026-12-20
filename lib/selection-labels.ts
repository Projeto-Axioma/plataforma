import type {
  ApplicationStatus,
  CourseModality,
  DocumentReviewStatus,
  EnrollmentDocType,
  GradeLevel,
  SchoolType,
} from "@/lib/api";

export const MODALITY_LABELS: Record<CourseModality, string> = {
  minicurso: "Minicursos",
  extensivo: "Curso Longo",
};

export const SCHOOL_TYPE_LABELS: Record<SchoolType, string> = {
  publica: "Escola pública",
  privada: "Escola privada",
};

export const GRADE_LEVEL_LABELS: Record<GradeLevel, string> = {
  "8_ef": "8º ano (ensino fundamental)",
  "9_ef": "9º ano (ensino fundamental)",
  "1_em": "1º ano (ensino médio)",
  "2_em": "2º ano (ensino médio)",
  "3_em": "3º ano (ensino médio)",
};

export const APPLICATION_STATUS_META: Record<
  ApplicationStatus,
  { label: string; badgeClass: string }
> = {
  inscrito: {
    label: "Inscrito",
    badgeClass: "border-primary/35 bg-primary/15 text-secondary",
  },
  convocado: {
    label: "Convocado",
    badgeClass: "border-computacao/40 bg-computacao/15 text-secondary",
  },
  lista_espera: {
    label: "Lista de espera",
    badgeClass: "border-dados/45 bg-dados/15 text-secondary",
  },
  nao_selecionado: {
    label: "Não selecionado",
    badgeClass: "border-secondary/25 bg-background text-secondary/75",
  },
  matriculado: {
    label: "Matriculado",
    badgeClass: "border-computacao bg-computacao text-white",
  },
  desistente: {
    label: "Desistente",
    badgeClass: "border-fisica/35 bg-fisica/10 text-fisica",
  },
};

export const DOC_TYPE_META: Record<
  EnrollmentDocType,
  { title: string; helper: string }
> = {
  identidade: {
    title: "Documento de identidade (RG ou CPF)",
    helper: "Cópia digitalizada frente e verso (PDF, PNG ou JPEG).",
  },
  comprovante_escolar: {
    title: "Comprovante de escolaridade",
    helper:
      "Declaração escolar atualizada ou boletim recente comprovando série.",
  },
  termo_aceite: {
    title: "Declaração de aceite assinada à mão",
    helper:
      "Assinada pelo estudante (18+ anos) ou pelo responsável legal (menores de 18 anos). O original também será entregue presencialmente.",
  },
};

export const DOC_REVIEW_STATUS_META: Record<
  DocumentReviewStatus,
  { label: string; badgeClass: string }
> = {
  pendente: {
    label: "Em análise",
    badgeClass: "border-primary/35 bg-primary/15 text-secondary",
  },
  aprovado: {
    label: "Aprovado",
    badgeClass: "border-computacao/40 bg-computacao/15 text-secondary",
  },
  pendencia_correcao: {
    label: "Correção solicitada",
    badgeClass: "border-dados/50 bg-dados/20 text-secondary",
  },
  recusado: {
    label: "Recusado",
    badgeClass: "border-fisica/40 bg-fisica/10 text-fisica",
  },
};

export function formatRemainingSeconds(totalSeconds: number): string {
  const clamped = Math.max(0, Math.floor(totalSeconds));
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const seconds = clamped % 60;
  return [hours, minutes, seconds]
    .map((part) => String(part).padStart(2, "0"))
    .join(":");
}

export function isMinorFromBirthDate(birthDateIso: string): boolean {
  if (!birthDateIso) return false;
  const parsed = new Date(`${birthDateIso}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return false;
  const today = new Date();
  let age = today.getFullYear() - parsed.getFullYear();
  const m = today.getMonth() - parsed.getMonth();
  if (m < 0 || (m === 0 && today.getDate() < parsed.getDate())) {
    age -= 1;
  }
  return age < 18;
}

/** Nome do documento que rege a seleção (link definitivo virá depois). */
export const REGULATION_TITLE =
  "Regulamento do Projeto Axioma (Versão 2027/1, v1.1)";

/** Idade mínima na data da inscrição (Regulamento, seção 1). */
export const MIN_APPLICANT_AGE = 12;

/** Texto curto sobre a prova de uma modalidade (Regulamento, seção 3.3). */
export function examRequirementLabel(decided: boolean | null): string {
  if (decided === null) return "A definir ao fim das inscrições";
  return decided ? "Com prova on-line" : "Sem prova: convocação direta";
}
