import type {
  ActivityGrading,
  ActivityKind,
  FeedbackMoment,
  GradeColumn,
  QuestionKind,
  StaffActivity,
  StudentActivityState,
} from "./activities.ts";
import { dateTimeText, durationText } from "./date-time.ts";
import { countText, numberText } from "./text.ts";

/** Textos e contas das atividades online que mais de uma tela usa. */

export const ACTIVITY_KIND_LABELS: Record<ActivityKind, string> = {
  lista: "Lista de exercícios",
  teste: "Teste",
  prova: "Prova",
  extra: "Atividade extra",
};

/** As três formas de avaliar, como o professor escolhe. */
export const GRADING_CHOICES: Array<{
  value: ActivityGrading;
  label: string;
  description: string;
}> = [
  {
    value: "acertos",
    label: "Vale nota pelos acertos",
    description:
      "O site corrige e lança a nota na planilha da turma. Questão aberta espera a sua correção.",
  },
  {
    value: "respondidas",
    label: "Vale nota por responder",
    description:
      "Quem responde ganha os pontos da questão, certa ou errada. A nota também vai sozinha para a planilha.",
  },
  {
    value: "sem_nota",
    label: "Não vale nota",
    description:
      "Serve para treinar: o aluno vê a correção, e nada entra na planilha de notas.",
  },
];

export const QUESTION_KIND_LABELS: Record<QuestionKind, string> = {
  multipla_escolha: "Múltipla escolha",
  numerica: "Resposta numérica",
  aberta: "Questão aberta",
};

export const FEEDBACK_LABELS: Record<FeedbackMoment, string> = {
  ao_entregar: "Assim que ele entregar",
  apos_prazo: "Depois do prazo de entrega",
  quando_liberar: "Quando eu liberar",
};

export function pointsText(points: number): string {
  return countText(points, "ponto", "pontos");
}

/** Em que pé está a atividade: "Rascunho", "Aberta até 14/03/2027 às 23:59"... */
export function activityStatus(
  activity: {
    published: boolean;
    closed: boolean;
    opens_at: string | null;
    due_at: string | null;
  },
  now = Date.now(),
): string {
  const { opens_at, due_at } = activity;
  if (!activity.published) return "Rascunho";
  if (activity.closed && due_at) return `Encerrada em ${dateTimeText(due_at)}`;
  if (opens_at && Date.parse(opens_at) > now) {
    return `Abre em ${dateTimeText(opens_at)}`;
  }
  return due_at ? `Aberta até ${dateTimeText(due_at)}` : "Aberta, sem prazo";
}

/** Pontos da atividade na escala da planilha, como a API calcula. */
export function gradeFromPoints(
  points: number,
  totalPoints: number,
  maxScore: number,
): number {
  return Math.round((points / totalPoints) * maxScore * 100) / 100;
}

/** Quanto a atividade pesaria na média, com as colunas que a turma já tem (de 0 a 1). */
export function shareOfAverage(
  weight: number,
  columns: GradeColumn[],
  columnId: string | null,
): number {
  const others = columns
    .filter((column) => column.id !== columnId)
    .reduce((sum, column) => sum + column.weight, 0);
  return weight / (weight + others);
}

/** As regras da atividade em frases, para o professor conferir antes de publicar. */
export function ruleSentences(
  activity: Pick<
    StaffActivity,
    | "grading"
    | "weight"
    | "max_score"
    | "columns"
    | "column_id"
    | "missing_counts_zero"
    | "time_limit_minutes"
    | "max_attempts"
    | "feedback"
    | "feedback_released"
  >,
): string[] {
  const { grading, weight, max_score, columns, column_id } = activity;
  const graded = grading !== "sem_nota";
  const choice = GRADING_CHOICES.find(({ value }) => value === grading);
  const sentences: string[] = [];
  if (graded) {
    const share = Math.round(shareOfAverage(weight, columns, column_id) * 100);
    sentences.push(
      `${choice?.label}, de 0 a ${numberText(max_score)}, com peso ${numberText(weight)}: ${share}% da média, contando as avaliações que a turma já tem.`,
    );
    if (activity.missing_counts_zero) {
      sentences.push("Quem não entregar até o prazo fica com zero.");
    }
  } else {
    sentences.push(`${choice?.label}.`);
  }
  if (activity.time_limit_minutes) {
    sentences.push(
      `Cada aluno tem ${durationText(activity.time_limit_minutes)} depois que começa.`,
    );
  }
  if (activity.max_attempts > 1) {
    sentences.push(
      `São até ${activity.max_attempts} tentativas, e vale a melhor.`,
    );
  }
  const shown = graded ? "a nota e a correção" : "a correção";
  if (activity.feedback === "ao_entregar") {
    sentences.push(`O aluno vê ${shown} assim que entrega.`);
  } else if (activity.feedback === "apos_prazo") {
    sentences.push(`O aluno vê ${shown} depois do prazo.`);
  } else {
    sentences.push(
      activity.feedback_released
        ? `Você já liberou ${shown} para os alunos.`
        : `O aluno só vê ${shown} quando você liberar.`,
    );
  }
  return sentences;
}

/** As regras da atividade para o aluno, antes de começar. */
export function studentRules({
  activity,
  feedback,
}: Pick<StudentActivityState, "activity" | "feedback">): string[] {
  const choice = GRADING_CHOICES.find(
    ({ value }) => value === activity.grading,
  );
  const graded = activity.grading !== "sem_nota";
  const rules = [
    `${countText(activity.question_count, "questão", "questões")}, ${pointsText(activity.total_points)} no total.`,
    activity.weight === null
      ? `${choice?.label}: é para treinar.`
      : `${choice?.label}, com peso ${numberText(activity.weight)} na média.`,
    activity.due_at
      ? `Entrega até ${dateTimeText(activity.due_at)}. Se o prazo acabar antes, o site entrega o que estiver salvo.`
      : "Sem prazo de entrega.",
  ];
  if (activity.time_limit_minutes) {
    rules.push(
      `Você tem ${durationText(activity.time_limit_minutes)} depois que começar, e o tempo não para se você fechar a página.`,
    );
  }
  rules.push(
    activity.max_attempts === 1
      ? "É uma tentativa só."
      : `São até ${activity.max_attempts} tentativas, e vale a melhor. Você usou ${activity.attempts_used}.`,
    {
      ao_entregar: `${graded ? "A nota e a correção aparecem" : "A correção aparece"} assim que você entregar.`,
      apos_prazo: `${graded ? "A nota e a correção aparecem" : "A correção aparece"} depois do prazo.`,
      quando_liberar: `${graded ? "A nota e a correção aparecem" : "A correção aparece"} quando a equipe liberar.`,
    }[feedback],
  );
  return rules;
}

/** Número como a API aceita: "3,5", "-2" ou "7/3". */
export function isNumberText(text: string): boolean {
  return /^[+\-−]?\d+([.,]\d+)?(\/\d+([.,]\d+)?)?$/.test(
    text.replace(/\s/g, ""),
  );
}

/** 0 -> "A". */
export function optionLetter(index: number): string {
  return String.fromCharCode(65 + index);
}
