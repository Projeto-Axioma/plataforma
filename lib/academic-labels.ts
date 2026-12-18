import type {
  AssessmentKind,
  AttendanceStatus,
  MaterialCategory,
} from "@/lib/api";

export const ATTENDANCE_STATUS_META: Record<
  AttendanceStatus,
  { label: string; badgeClass: string }
> = {
  presente: {
    label: "Presente",
    badgeClass: "border-computacao bg-computacao text-white",
  },
  justificada: {
    label: "Justificada",
    badgeClass: "border-dados bg-dados/25 text-secondary",
  },
  falta: {
    label: "Falta",
    badgeClass: "border-fisica bg-fisica/15 text-fisica",
  },
};

export const ASSESSMENT_KIND_LABELS: Record<AssessmentKind, string> = {
  teste: "Teste (por questão)",
  apresentacao: "Apresentação",
  lista: "Lista de exercícios",
  prova: "Prova",
  extra: "Atividade extra",
};

export const MATERIAL_CATEGORY_META: Record<
  MaterialCategory,
  { label: string; badgeClass: string }
> = {
  nota_aula: {
    label: "Notas de Aula",
    badgeClass: "border-primary/35 bg-primary/15 text-secondary",
  },
  exercicio: {
    label: "Lista de Exercícios",
    badgeClass: "border-computacao/40 bg-computacao/15 text-secondary",
  },
  prova: {
    label: "Prova",
    badgeClass: "border-fisica/35 bg-fisica/10 text-fisica",
  },
  gabarito: {
    label: "Gabarito",
    badgeClass: "border-dados/45 bg-dados/20 text-secondary",
  },
  referencia: {
    label: "Referência",
    badgeClass: "border-secondary/20 bg-background text-secondary",
  },
};
