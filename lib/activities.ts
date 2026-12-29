import {
  apiRequest,
  jsonBody,
  type AssessmentKind,
  type ExamAttemptStatus,
} from "./api.ts";

/**
 * Listas, testes e provas online das turmas (api/app/api/v1/activities.py e
 * student_activities.py). As regras de correção e de nota ficam em
 * api/app/services/activities.py.
 */

export type ActivityKind = Exclude<AssessmentKind, "apresentacao">;

/** Como a atividade vira nota. */
export type ActivityGrading = "acertos" | "respondidas" | "sem_nota";

/** Quando o aluno vê a nota e a correção. */
export type FeedbackMoment = "ao_entregar" | "apos_prazo" | "quando_liberar";

export type QuestionKind = "multipla_escolha" | "numerica" | "aberta";

export interface ActivityInput {
  title: string;
  kind: ActivityKind;
  instructions: string;
  grading: ActivityGrading;
  weight: number;
  max_score: number;
  /** Coluna da planilha de notas que já existe. Sem ela, a publicação cria uma. */
  column_id: string | null;
  missing_counts_zero: boolean;
  opens_at: string | null;
  due_at: string | null;
  time_limit_minutes: number | null;
  max_attempts: number;
  feedback: FeedbackMoment;
}

export interface QuestionInput {
  kind: QuestionKind;
  statement: string;
  options: string[];
  /** A letra certa ou o número; nulo em questão aberta. */
  correct_answer: string | null;
  tolerance: number;
  explanation: string;
  points: number;
  is_annulled: boolean;
}

/* Equipe */

export interface GradeColumn {
  id: string;
  title: string;
  kind: AssessmentKind;
  weight: number;
  max_score: number;
  activity_id: string | null;
  has_grades: boolean;
}

export interface StaffActivityItem {
  id: string;
  title: string;
  kind: ActivityKind;
  grading: ActivityGrading;
  published: boolean;
  opens_at: string | null;
  due_at: string | null;
  closed: boolean;
  question_count: number;
  students_delivered: number;
  waiting_review: number;
}

export interface CourseActivities {
  course_id: string;
  course_name: string;
  enrolled_count: number;
  activities: StaffActivityItem[];
}

export interface StaffQuestion extends QuestionInput {
  id: string;
}

export interface StaffActivity extends ActivityInput {
  id: string;
  course_id: string;
  course_name: string;
  feedback_released: boolean;
  published: boolean;
  closed: boolean;
  /** A turma já começou a responder: as questões não entram, saem nem mudam de ordem. */
  has_attempts: boolean;
  questions: StaffQuestion[];
  columns: GradeColumn[];
}

export interface AttemptSummary {
  id: string;
  number: number;
  status: ExamAttemptStatus;
  submitted_at: string | null;
  points: number | null;
}

export interface StudentResult {
  student_user_id: string;
  full_name: string;
  attempts: AttemptSummary[];
  /** Nota na planilha, e se alguém a lançou ou ajustou à mão. */
  score: number | null;
  adjusted: boolean;
}

export interface QuestionStats {
  question_id: string;
  answered: number;
  correct: number | null;
}

export interface ActivityResults {
  total_points: number;
  delivered: number;
  students: StudentResult[];
  questions: QuestionStats[];
}

export interface ReviewedAnswer {
  question_id: string;
  value: string | null;
  points: number | null;
  correct: boolean | null;
  given_points: number | null;
  comment: string;
}

export interface AttemptReview {
  attempt: AttemptSummary;
  student_name: string;
  answers: ReviewedAnswer[];
}

const ACADEMIC = "/api/v1/academic";

export function listCourseActivities(
  courseId: string,
): Promise<CourseActivities> {
  return apiRequest(`${ACADEMIC}/courses/${courseId}/activities`);
}

export function createActivity(
  courseId: string,
  input: ActivityInput,
): Promise<StaffActivity> {
  return apiRequest(
    `${ACADEMIC}/courses/${courseId}/activities`,
    jsonBody("POST", input),
  );
}

export function getActivity(activityId: string): Promise<StaffActivity> {
  return apiRequest(`${ACADEMIC}/activities/${activityId}`);
}

export function updateActivity(
  activityId: string,
  input: ActivityInput,
): Promise<StaffActivity> {
  return apiRequest(
    `${ACADEMIC}/activities/${activityId}`,
    jsonBody("PUT", input),
  );
}

export function publishActivity(activityId: string): Promise<StaffActivity> {
  return apiRequest(`${ACADEMIC}/activities/${activityId}/publish`, {
    method: "POST",
  });
}

export function deleteActivity(activityId: string): Promise<void> {
  return apiRequest(`${ACADEMIC}/activities/${activityId}`, {
    method: "DELETE",
  });
}

export function releaseFeedback(
  activityId: string,
  released: boolean,
): Promise<StaffActivity> {
  return apiRequest(
    `${ACADEMIC}/activities/${activityId}/feedback-release`,
    jsonBody("PUT", { released }),
  );
}

export function addQuestion(
  activityId: string,
  input: QuestionInput,
): Promise<StaffActivity> {
  return apiRequest(
    `${ACADEMIC}/activities/${activityId}/questions`,
    jsonBody("POST", input),
  );
}

export function updateQuestion(
  questionId: string,
  input: QuestionInput,
): Promise<StaffActivity> {
  return apiRequest(
    `${ACADEMIC}/activity-questions/${questionId}`,
    jsonBody("PUT", input),
  );
}

export function deleteQuestion(questionId: string): Promise<StaffActivity> {
  return apiRequest(`${ACADEMIC}/activity-questions/${questionId}`, {
    method: "DELETE",
  });
}

export function reorderQuestions(
  activityId: string,
  questionIds: string[],
): Promise<StaffActivity> {
  return apiRequest(
    `${ACADEMIC}/activities/${activityId}/question-order`,
    jsonBody("PUT", { question_ids: questionIds }),
  );
}

export function getActivityResults(
  activityId: string,
): Promise<ActivityResults> {
  return apiRequest(`${ACADEMIC}/activities/${activityId}/results`);
}

export function getAttempt(attemptId: string): Promise<AttemptReview> {
  return apiRequest(`${ACADEMIC}/activity-attempts/${attemptId}`);
}

export function reviewAttempt(
  attemptId: string,
  answers: Array<{
    question_id: string;
    points: number | null;
    comment: string;
  }>,
): Promise<AttemptReview> {
  return apiRequest(
    `${ACADEMIC}/activity-attempts/${attemptId}/review`,
    jsonBody("PUT", { answers }),
  );
}

export function restoreGrade(
  activityId: string,
  studentId: string,
): Promise<void> {
  return apiRequest(
    `${ACADEMIC}/activities/${activityId}/students/${studentId}/restore-grade`,
    { method: "POST" },
  );
}

/* Aluno */

export interface StudentActivityItem {
  id: string;
  course_id: string;
  course_name: string;
  title: string;
  kind: ActivityKind;
  grading: ActivityGrading;
  /** Nulos quando não vale nota. */
  weight: number | null;
  max_score: number | null;
  phase: "em_breve" | "aberta" | "encerrada";
  opens_at: string | null;
  due_at: string | null;
  time_limit_minutes: number | null;
  max_attempts: number;
  attempts_used: number;
  in_progress: boolean;
  question_count: number;
  total_points: number;
  /** Melhor entrega, quando a correção já está liberada e terminada. */
  best_points: number | null;
}

export interface QuestionFeedback {
  points: number | null;
  correct: boolean | null;
  comment: string;
  /** Só depois que não dá mais para tentar de novo. */
  correct_answer: string | null;
  explanation: string;
}

export interface StudentQuestion {
  id: string;
  kind: QuestionKind;
  statement: string;
  options: string[];
  points: number;
  is_annulled: boolean;
  value: string | null;
  feedback: QuestionFeedback | null;
}

export interface StudentAttempt {
  number: number;
  status: ExamAttemptStatus;
  submitted_at: string | null;
  /** Segundos até o fim, pelo relógio do servidor; nulo se não há limite. */
  remaining_seconds: number | null;
  points: number | null;
}

export interface StudentActivityState {
  activity: StudentActivityItem;
  instructions: string;
  feedback: FeedbackMoment;
  feedback_visible: boolean;
  can_start: boolean;
  /** A tentativa em andamento ou, sem ela, a última entrega. */
  attempt: StudentAttempt | null;
  questions: StudentQuestion[];
}

const MINE = `${ACADEMIC}/student-activities`;

export function listMyActivities(): Promise<StudentActivityItem[]> {
  return apiRequest(MINE);
}

export function getMyActivity(
  activityId: string,
): Promise<StudentActivityState> {
  return apiRequest(`${MINE}/${activityId}`);
}

export function startActivity(
  activityId: string,
): Promise<StudentActivityState> {
  return apiRequest(`${MINE}/${activityId}/attempts`, { method: "POST" });
}

export function saveActivityAnswer(
  activityId: string,
  questionId: string,
  value: string,
): Promise<void> {
  return apiRequest(`${MINE}/${activityId}/answers/${questionId}`, {
    ...jsonBody("PUT", { value }),
    // Termina de enviar mesmo que a pessoa feche a página.
    keepalive: true,
  });
}

export function submitActivity(
  activityId: string,
): Promise<StudentActivityState> {
  return apiRequest(`${MINE}/${activityId}/submit`, { method: "POST" });
}

/* Avisos do início do painel */

export interface ClassNotices {
  forum: Array<{
    course_id: string;
    course_name: string;
    /** Perguntas de outras pessoas sem nenhuma resposta. */
    unanswered: number;
    /** Conversas com aviso de aluno à espera; só para quem modera. */
    reported: number;
  }>;
  /** Chegou resposta a uma pergunta da própria pessoa. */
  replies: Array<{ question_id: string; title: string }>;
  /** Atividades abertas que o aluno ainda não entregou. */
  open_activities: Array<{
    activity_id: string;
    title: string;
    course_name: string;
    due_at: string | null;
  }>;
  /** Atividades com questão aberta à espera de correção. */
  reviews: Array<{
    activity_id: string;
    title: string;
    course_name: string;
    waiting: number;
  }>;
}

export function getClassNotices(): Promise<ClassNotices> {
  return apiRequest(`${ACADEMIC}/notices`);
}
