export type UserRole = "ADM" | "SUPERVISOR" | "MEMBRO" | "ALUNO" | "PUBLICO";

export type AuthProviderKind = "local" | "google";

export type CourseModality = "minicurso" | "extensivo";

export type SchoolType = "publica" | "privada";

export type GradeLevel = "8_ef" | "9_ef" | "1_em" | "2_em" | "3_em";

export type ApplicationStatus =
  | "inscrito"
  | "convocado"
  | "lista_espera"
  | "nao_selecionado"
  | "matriculado"
  | "desistente";

export type ExamAttemptStatus = "em_andamento" | "enviada" | "corrigida";

export type EnrollmentDocType =
  | "identidade"
  | "comprovante_escolar"
  | "termo_aceite";

export type DocumentReviewStatus =
  | "pendente"
  | "aprovado"
  | "pendencia_correcao"
  | "recusado";

export type SessionStatus = "aberta" | "encerrada";

export type AttendanceStatus = "presente" | "falta" | "justificada";

export type AttendanceMethod = "manual" | "qr";

export type AssessmentKind =
  | "teste"
  | "apresentacao"
  | "lista"
  | "prova"
  | "extra";

export type MaterialCategory =
  | "nota_aula"
  | "exercicio"
  | "prova"
  | "gabarito"
  | "referencia";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  auth_provider: AuthProviderKind;
  is_active: boolean;
  created_at: string;
}

export interface AuthConfig {
  google_oauth_enabled: boolean;
  dev_auth_bypass: boolean;
  institutional_domain: string;
  /** Endereço público da API (`PUBLIC_API_URL`). Ausente quando não configurado. */
  public_api_url?: string | null;
}

export interface AuthSessionResponse {
  user: AuthUser;
}

export interface SessionStatusResponse {
  authenticated: boolean;
  user: AuthUser | null;
}

export const AUTH_CHANGED_EVENT = "axioma-auth-changed";

export function notifyAuthChanged(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));
  }
}

export interface AdminUserItem extends AuthUser {
  is_protected_owner: boolean;
}

export interface AdminUsersListResponse {
  total: number;
  items: AdminUserItem[];
}

export interface EditionPublic {
  id: string;
  code: string;
  title: string;
  status: string;
  minicursos_vacancies: number;
  extensivo_vacancies_each: number;
  registration_open: boolean;
  /** Quando o ADM encerrou as inscrições; nulo se estão abertas ou nunca foram encerradas. */
  registration_closed_at?: string | null;
  exam_open: boolean;
  exam_duration_minutes: number;
  starts_at: string | null;
  ends_at: string | null;
  created_at: string;
}

export interface CoursePublic {
  id: string;
  edition_id: string;
  slug: string;
  name: string;
  modality: CourseModality;
  capacity: number;
  is_active: boolean;
}

/** Edição vista pelas telas de seleção: janela da prova e publicação do resultado. */
export interface SelectionEditionPublic extends EditionPublic {
  exam_starts_at: string | null;
  exam_ends_at: string | null;
  results_published: boolean;
  /** Haverá prova na modalidade? `null` enquanto as inscrições estão abertas. */
  minicurso_exam_required: boolean | null;
  extensivo_exam_required: boolean | null;
}

export interface SelectionCurrentResponse {
  edition: SelectionEditionPublic;
  courses: CoursePublic[];
  published_questions_count: number;
  total_exam_points: number;
}

export interface ApplicationCreateInput {
  modality: CourseModality;
  is_returning_student: boolean;
  first_choice_course_id?: string | null;
  second_choice_course_id?: string | null;
  /** Cursos longos: cursar a 1ª e a 2ª opção ao mesmo tempo. */
  wants_both_courses?: boolean;
  school_name: string;
  school_type: SchoolType;
  grade_level: GradeLevel;
  birth_date: string;
  /** Município e bairro onde o candidato mora. */
  city: string;
  neighborhood: string;
  available_saturdays: boolean;
  partner_institution?: string | null;
  achievements?: string | null;
  guardian_name?: string | null;
  guardian_email?: string | null;
  previous_edition_note?: string | null;
  /** "Li e concordo com o Regulamento e a Chamada" (obrigatória). */
  accepts_regulation: boolean;
  /** Menor de 18 anos: responsável legal ciente e de acordo (obrigatória). */
  guardian_consent?: boolean;
}

export interface ApplicationPublic {
  id: string;
  edition_id: string;
  user_id: string;
  modality: CourseModality;
  is_returning_student: boolean;
  first_choice_course_id: string | null;
  second_choice_course_id: string | null;
  assigned_course_id: string | null;
  wants_both_courses: boolean;
  /** Segundo curso longo (vaga nas duas opções ou reingresso em dois cursos). */
  assigned_second_course_id: string | null;
  first_choice_name: string | null;
  second_choice_name: string | null;
  assigned_course_name: string | null;
  assigned_second_course_name: string | null;
  school_name: string;
  school_type: SchoolType;
  grade_level: GradeLevel;
  birth_date: string;
  /** Nulos nas inscrições anteriores a essas perguntas. */
  city: string | null;
  neighborhood: string | null;
  available_saturdays: boolean | null;
  partner_institution: string | null;
  achievements: string | null;
  guardian_name: string | null;
  guardian_email: string | null;
  previous_edition_note: string | null;
  status: ApplicationStatus;
  /** Nulo para o candidato até o resultado da edição ser publicado. */
  exam_score: number | null;
  /** Nulo para o candidato até o resultado da edição ser publicado. */
  ranking_position: number | null;
  regulation_accepted_at: string | null;
  guardian_consent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ApplicationMeResponse {
  application: ApplicationPublic | null;
}

export interface AdminApplicationItem extends ApplicationPublic {
  admin_notes: string | null;
  /** Reingresso: true com matrícula anterior encontrada, false sem ela, null sem reingresso. */
  returning_verified: boolean | null;
  user_name: string;
  user_email: string;
  user_role: UserRole;
  approved_docs_count: number;
  total_docs_count: number;
}

export interface AdminApplicationsListResponse {
  total: number;
  items: AdminApplicationItem[];
}

/** Inscrição vista por quem não é ADM: sem dados pessoais nem documentos. */
export interface SupervisorApplicationItem {
  id: string;
  edition_id: string;
  modality: CourseModality;
  is_returning_student: boolean;
  returning_verified: boolean | null;
  wants_both_courses: boolean;
  first_choice_course_id: string | null;
  second_choice_course_id: string | null;
  assigned_course_id: string | null;
  assigned_second_course_id: string | null;
  first_choice_name: string | null;
  second_choice_name: string | null;
  assigned_course_name: string | null;
  assigned_second_course_name: string | null;
  grade_level: GradeLevel;
  status: ApplicationStatus;
  exam_score: number | null;
  ranking_position: number | null;
  user_name: string;
  user_role: UserRole;
  created_at: string;
  updated_at: string;
}

export type SelectionApplicationItem =
  | AdminApplicationItem
  | SupervisorApplicationItem;

export interface SelectionApplicationsListResponse {
  total: number;
  items: SelectionApplicationItem[];
}

export interface RankingRunResponse {
  convocados_minicurso: number;
  convocados_extensivo: number;
  lista_espera: number;
  course_allocations: Record<string, number>;
  attempts_finalized?: number;
  /** Semente do sorteio de desempate de cada modalidade classificada. */
  tiebreak_seeds: Record<string, string>;
  /** Convocados e matriculados mantidos na vaga. */
  seat_holders_kept: number;
  /** Convocados nas duas opções de curso longo. */
  double_course_allocations: number;
  /** Houve prova em cada modalidade. */
  exam_required: Record<string, boolean>;
}

export interface CourseDemand {
  course_id: string;
  slug: string;
  name: string;
  capacity: number;
  demand: number;
}

export interface ModalityExamRequirement {
  modality: CourseModality;
  applicants: number;
  vacancies: number;
  /** Com as inscrições de agora, haveria prova? */
  exam_required_now: boolean;
  /** Decisão gravada ao encerrar as inscrições (null enquanto abertas). */
  exam_required: boolean | null;
  has_attempts: boolean;
  courses: CourseDemand[];
}

export interface ExamRequirementResponse {
  registration_open: boolean;
  modalities: ModalityExamRequirement[];
}

export interface CandidateExamQuestion {
  id: string;
  order_index: number;
  statement: string;
  options_json: Record<string, string>;
  points: number;
  is_annulled: boolean;
}

export interface AdminExamQuestion extends CandidateExamQuestion {
  edition_id: string;
  correct_option: string;
  is_published: boolean;
  created_at: string;
}

export interface AdminExamQuestionUpdateResponse extends AdminExamQuestion {
  regraded_attempts: number;
}

export interface ExamQuestionCreateInput {
  order_index: number;
  statement: string;
  options_json: Record<string, string>;
  correct_option: "A" | "B" | "C" | "D" | "E";
  points: number;
  is_published: boolean;
}

export interface ExamQuestionUpdateInput {
  order_index?: number;
  statement?: string;
  options_json?: Record<string, string>;
  correct_option?: "A" | "B" | "C" | "D" | "E";
  points?: number;
  is_annulled?: boolean;
  is_published?: boolean;
}

export interface ExamAnswerPublic {
  question_id: string;
  selected_option: string;
  updated_at: string;
}

export interface ExamAttemptPublic {
  id: string;
  application_id: string;
  edition_id: string;
  started_at: string;
  expires_at: string;
  submitted_at: string | null;
  status: ExamAttemptStatus;
  /** Nulo para o candidato até o resultado da edição ser publicado. */
  score: number | null;
}

export interface ExamAttemptStateResponse {
  attempt: ExamAttemptPublic | null;
  questions: CandidateExamQuestion[];
  answers: ExamAnswerPublic[];
  max_score: number;
  remaining_seconds: number;
  results_published?: boolean;
}

export interface EnrollmentDocumentPublic {
  id: string;
  application_id: string;
  doc_type: EnrollmentDocType;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  review_status: DocumentReviewStatus;
  review_note: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EnrollmentMeResponse {
  application: ApplicationPublic | null;
  required_doc_types: EnrollmentDocType[];
  documents: EnrollmentDocumentPublic[];
}

export interface AdminEnrollmentItem {
  application: AdminApplicationItem;
  documents: EnrollmentDocumentPublic[];
  ready_to_confirm: boolean;
}

export interface AdminEnrollmentsListResponse {
  total: number;
  items: AdminEnrollmentItem[];
}

export interface AcademicCourseSummary {
  id: string;
  edition_id: string;
  slug: string;
  name: string;
  modality: CourseModality;
  capacity: number;
  // Campos internos da equipe: a API os omite na resposta para o aluno.
  github_path?: string | null;
  sheets_spreadsheet_id?: string | null;
  sheets_tab_name?: string | null;
  last_synced_at?: string | null;
  enrolled_count: number;
  sessions_count: number;
  assessments_count: number;
  materials_count: number;
}

export interface CourseRosterStudent {
  student_user_id: string;
  full_name: string;
  email: string;
  application_id: string;
  total_sessions: number;
  present_count: number;
  justified_count: number;
  absent_count: number;
  frequency_pct: number;
  eligible_certificate: boolean;
  dropout_alert: boolean;
}

export interface CourseRosterResponse {
  course: AcademicCourseSummary;
  students: CourseRosterStudent[];
}

export interface ClassSessionPublic {
  id: string;
  course_id: string;
  session_date: string;
  topic: string;
  status: SessionStatus;
  qr_expires_at: string | null;
  /** Alunos contados na sala por quem encerrou a chamada. */
  head_count: number | null;
  created_at: string;
}

/** Um código do QR da sala e quanto tempo ele fica na tela. */
export interface QRFrame {
  svg_data_uri: string;
  seconds: number;
}

/** Celular com que o aluno marca a própria presença. */
export interface RosterPhone {
  id: string;
  label: string;
  registered_at: string;
}

export interface WaitingPhone extends RosterPhone {
  /** O aluno leu o QR desta aula com ele. */
  scanned_here: boolean;
}

export interface AttendanceRowItem {
  student_user_id: string;
  full_name: string;
  email: string;
  status: AttendanceStatus | null;
  method: AttendanceMethod | null;
  marked_at: string | null;
  /** Quando o aluno leu o QR depois de a equipe já ter lançado outra coisa. */
  refused_checkin_at: string | null;
  phone: RosterPhone | null;
  waiting_phone: WaitingPhone | null;
  note: string | null;
  frequency_pct: number;
  eligible_certificate: boolean;
  dropout_alert: boolean;
}

export interface SessionAttendanceResponse {
  session: ClassSessionPublic;
  rows: AttendanceRowItem[];
}

export interface SessionCloseResponse {
  session: ClassSessionPublic;
  absentees_marked: number;
  dropout_alerts: CourseRosterStudent[];
}

export interface StudentAttendanceSessionItem {
  session_id: string;
  course_id: string;
  course_name: string;
  session_date: string;
  topic: string;
  session_status: SessionStatus;
  attendance_status: AttendanceStatus | null;
  method: AttendanceMethod | null;
  note: string | null;
}

export interface StudentAttendanceCourseSummary {
  course_id: string;
  course_name: string;
  total_sessions: number;
  present_count: number;
  justified_count: number;
  absent_count: number;
  frequency_pct: number;
  eligible_certificate: boolean;
  dropout_alert: boolean;
  sessions: StudentAttendanceSessionItem[];
}

export interface StudentAttendanceMeResponse {
  courses: StudentAttendanceCourseSummary[];
}

export interface AssessmentPublic {
  id: string;
  course_id: string;
  title: string;
  kind: AssessmentKind;
  weight: number;
  max_score: number;
  question_count: number;
  due_date: string | null;
  answer_key_url: string | null;
  answer_key_released: boolean;
  /** Atividade online que preenche a coluna. */
  activity_id: string | null;
  created_at: string;
}

export interface GradeEntryPublic {
  assessment_id: string;
  student_user_id: string;
  score: number;
  question_scores_json: Record<string, number>;
  feedback: string | null;
  updated_at: string;
}

export interface GradebookStudentRow {
  student_user_id: string;
  full_name: string;
  email: string;
  weighted_average: number | null;
  grades: Record<string, GradeEntryPublic>;
}

export interface CourseGradebookResponse {
  course: AcademicCourseSummary;
  assessments: AssessmentPublic[];
  students: GradebookStudentRow[];
}

export interface StudentAssessmentGradeItem {
  assessment_id: string;
  title: string;
  kind: AssessmentKind;
  weight: number;
  max_score: number;
  question_count: number;
  due_date: string | null;
  answer_key_released: boolean;
  answer_key_url: string | null;
  score: number | null;
  question_scores_json: Record<string, number>;
  feedback: string | null;
  /** Atividade online da nota, e se o professor ainda não a liberou. */
  activity_id: string | null;
  score_withheld: boolean;
}

export interface StudentCourseGradesResponse {
  course_id: string;
  course_name: string;
  modality: CourseModality;
  weighted_average: number | null;
  frequency_pct: number;
  eligible_certificate: boolean;
  assessments: StudentAssessmentGradeItem[];
}

export interface StudentGradesMeResponse {
  include_cr_in_certificate: boolean;
  courses: StudentCourseGradesResponse[];
}

export interface CourseMaterialPublic {
  id: string;
  course_id: string;
  title: string;
  category: MaterialCategory;
  github_path: string | null;
  external_url: string;
  is_released: boolean;
  released_at: string | null;
  created_at: string;
}

export interface SheetsStatusResponse {
  configured: boolean;
  service_account_email: string | null;
}

export interface SheetsPushResponse {
  rows_written: number;
  tab_name: string;
  service_account_email: string;
  last_synced_at: string;
}

export interface GradeDiffChangePublic {
  student_user_id: string;
  student_email: string;
  student_name: string;
  assessment_id: string;
  assessment_title: string;
  old_score: number | null;
  new_score: number;
}

export interface SheetsPullPreviewResponse {
  changes: GradeDiffChangePublic[];
  unchanged_count: number;
  warnings: string[];
}

export interface SheetsPullApplyResponse {
  applied_count: number;
  last_synced_at: string;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** O que dizer à pessoa quando uma chamada falha. */
export function errorText(error: unknown): string {
  if (error instanceof ApiError && error.status !== 0) return error.message;
  return "Não foi possível falar com o site. Confira a internet e tente de novo.";
}

/** Opções de uma chamada que manda dados em JSON. */
export function jsonBody(method: "POST" | "PUT", body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) };
}

export function getApiBaseUrl(): string {
  return "/api/backend";
}

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const record = payload as Record<string, unknown>;
  const detail = record.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    if (first && typeof first === "object" && "msg" in first) {
      // O Pydantic põe "Value error, " antes das mensagens escritas na API.
      return String((first as Record<string, unknown>).msg).replace(
        /^Value error, /,
        "",
      );
    }
  }
  return fallback;
}

/*
 * Chamadas à API em andamento. O rodapé do painel (RodapeAssentado) espera a
 * tela parar de buscar dados antes de aparecer, para não ser empurrado.
 */
let chamadasEmAndamento = 0;
let ultimaAtividade = 0;

/**
 * Resolve quando não há chamada em andamento há `ociosoMs`, ou ao passar de
 * `limiteMs` (uma chamada pendurada não segura a tela para sempre).
 */
export function aguardarRedeAssentar(
  ociosoMs = 600,
  limiteMs = 8000,
): Promise<void> {
  const inicio = Date.now();
  return new Promise((resolver) => {
    const verificar = () => {
      const agora = Date.now();
      const parada = agora - Math.max(ultimaAtividade, inicio);
      if (
        (chamadasEmAndamento === 0 && parada >= ociosoMs) ||
        agora - inicio >= limiteMs
      ) {
        resolver();
        return;
      }
      window.setTimeout(verificar, 100);
    };
    verificar();
  });
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  chamadasEmAndamento += 1;
  ultimaAtividade = Date.now();
  try {
    return await executarRequisicao<T>(path, init);
  } finally {
    chamadasEmAndamento -= 1;
    ultimaAtividade = Date.now();
  }
}

async function executarRequisicao<T>(
  path: string,
  init: RequestInit,
): Promise<T> {
  const headers = new Headers(init.headers);
  if (
    init.body &&
    !(init.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      headers,
      credentials: "include",
    });
  } catch {
    throw new ApiError(
      0,
      "Não foi possível conectar à API local. Confirme se o serviço da API está em execução.",
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json() : null;

  if (!response.ok) {
    throw new ApiError(
      response.status,
      extractErrorMessage(
        payload,
        `Erro ao comunicar com o servidor (${response.status}).`,
      ),
    );
  }

  return payload as T;
}

export function getAuthConfig(): Promise<AuthConfig> {
  return apiRequest<AuthConfig>("/api/v1/auth/config", { cache: "no-store" });
}

export function getCurrentSession(): Promise<AuthSessionResponse> {
  return apiRequest<AuthSessionResponse>("/api/v1/auth/me", {
    cache: "no-store",
  });
}

export function getSessionStatus(): Promise<SessionStatusResponse> {
  return apiRequest<SessionStatusResponse>("/api/v1/auth/session", {
    cache: "no-store",
  });
}

export async function registerAccount(input: {
  full_name: string;
  email: string;
  password: string;
}): Promise<AuthSessionResponse> {
  const result = await apiRequest<AuthSessionResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(input),
  });
  notifyAuthChanged();
  return result;
}

export async function loginWithPassword(input: {
  email: string;
  password: string;
}): Promise<AuthSessionResponse> {
  const result = await apiRequest<AuthSessionResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(input),
  });
  notifyAuthChanged();
  return result;
}

export async function logoutSession(): Promise<{ message: string }> {
  const result = await apiRequest<{ message: string }>("/api/v1/auth/logout", {
    method: "POST",
  });
  notifyAuthChanged();
  return result;
}

export async function logoutAllSessions(): Promise<{ message: string }> {
  const result = await apiRequest<{ message: string }>(
    "/api/v1/auth/logout-all",
    { method: "POST" },
  );
  notifyAuthChanged();
  return result;
}

export function requestPasswordReset(
  email: string,
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/api/v1/auth/password-reset/request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

/** Pedido de senha nova à espera de um ADM. */
export interface WaitingPasswordReset {
  email: string;
  full_name: string;
  requested_at: string;
}

export interface PasswordResetLink {
  email: string;
  full_name: string;
  /** Vai no link. A API não o mostra de novo. */
  code: string;
  expires_at: string;
}

export function listWaitingPasswordResets(): Promise<WaitingPasswordReset[]> {
  return apiRequest<WaitingPasswordReset[]>("/api/v1/admin/password-resets", {
    cache: "no-store",
  });
}

/** Gera o link e cancela os anteriores da mesma conta. */
export function issuePasswordResetLink(
  email: string,
): Promise<PasswordResetLink> {
  return apiRequest<PasswordResetLink>("/api/v1/admin/password-resets", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export function confirmPasswordReset(input: {
  token: string;
  new_password: string;
}): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/api/v1/auth/password-reset/confirm", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function devLoginAsRole(
  role: UserRole,
): Promise<AuthSessionResponse> {
  const result = await apiRequest<AuthSessionResponse>(
    "/api/v1/auth/dev-login",
    {
      method: "POST",
      body: JSON.stringify({ role }),
    },
  );
  notifyAuthChanged();
  return result;
}

export interface AdminUserCreateRequest {
  email: string;
  full_name?: string | null;
  role: "ADM" | "SUPERVISOR" | "MEMBRO";
  is_active?: boolean;
}

export function listAdminUsers(): Promise<AdminUsersListResponse> {
  return apiRequest<AdminUsersListResponse>("/api/v1/admin/users", {
    cache: "no-store",
  });
}

export function createAdminUser(
  payload: AdminUserCreateRequest,
): Promise<AdminUserItem> {
  return apiRequest<AdminUserItem>("/api/v1/admin/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateAdminUser(
  userId: string,
  input: { role?: UserRole; is_active?: boolean },
): Promise<AdminUserItem> {
  return apiRequest<AdminUserItem>(`/api/v1/admin/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function listEditions(): Promise<EditionPublic[]> {
  return apiRequest<EditionPublic[]>("/api/v1/editions", {
    cache: "no-store",
  });
}

export function getCurrentSelection(): Promise<SelectionCurrentResponse> {
  return apiRequest<SelectionCurrentResponse>("/api/v1/selection/current", {
    cache: "no-store",
  });
}

export function getMyApplication(): Promise<ApplicationMeResponse> {
  return apiRequest<ApplicationMeResponse>("/api/v1/selection/applications/me", {
    cache: "no-store",
  });
}

export function createApplication(
  input: ApplicationCreateInput,
): Promise<ApplicationPublic> {
  return apiRequest<ApplicationPublic>("/api/v1/selection/applications", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateAdminEdition(
  editionId: string,
  input: {
    status?: string;
    registration_open?: boolean;
    exam_open?: boolean;
    exam_duration_minutes?: number;
    /** ISO 8601 com fuso; `null` apaga o limite. */
    exam_starts_at?: string | null;
    exam_ends_at?: string | null;
  },
): Promise<SelectionEditionPublic> {
  return apiRequest<SelectionEditionPublic>(
    `/api/v1/admin/selection/editions/${editionId}`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
  );
}

export function setSelectionResultsPublished(
  editionId: string,
  published: boolean,
): Promise<SelectionEditionPublic> {
  return apiRequest<SelectionEditionPublic>(
    `/api/v1/admin/selection/editions/${editionId}/results`,
    {
      method: "POST",
      body: JSON.stringify({ published }),
    },
  );
}

export function listAdminApplications(filters?: {
  modality?: CourseModality;
  status?: ApplicationStatus;
  returning_only?: boolean;
}): Promise<SelectionApplicationsListResponse> {
  const params = new URLSearchParams();
  if (filters?.modality) params.set("modality", filters.modality);
  if (filters?.status) params.set("status", filters.status);
  if (filters?.returning_only) params.set("returning_only", "true");
  const suffix = params.toString() ? `?${params.toString()}` : "";
  // ADM recebe a inscrição completa; SUPERVISOR, sem dados pessoais.
  return apiRequest<SelectionApplicationsListResponse>(
    `/api/v1/admin/selection/applications${suffix}`,
    { cache: "no-store" },
  );
}

export function updateAdminApplication(
  applicationId: string,
  input: {
    status?: ApplicationStatus;
    assigned_course_id?: string | null;
    /** Segundo curso longo; `null` retira. */
    assigned_second_course_id?: string | null;
    admin_notes?: string | null;
    /** Correção de onde o aluno mora. */
    city?: string;
    neighborhood?: string;
  },
): Promise<AdminApplicationItem> {
  return apiRequest<AdminApplicationItem>(
    `/api/v1/admin/selection/applications/${applicationId}`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
  );
}

/** Empate por sorteio e nenhuma convocação acima das vagas (sem opções). */
export function runEditionRanking(
  editionId: string,
): Promise<RankingRunResponse> {
  return apiRequest<RankingRunResponse>(
    `/api/v1/admin/selection/editions/${editionId}/run-ranking`,
    {
      method: "POST",
      body: JSON.stringify({}),
    },
  );
}

/** Vínculo da edição atual com uma planilha ou uma pasta do Drive (só ADM). */
export interface DriveLinkResponse {
  edition_code: string;
  configured: boolean;
  service_account_email: string | null;
  url: string | null;
  /** Preenchido ao conferir o acesso; false: o Google não deixou ver. */
  sharing_checked: boolean | null;
}

export interface ApplicationsSheetsResponse extends DriveLinkResponse {
  tab_name: string;
  last_synced_at: string | null;
  /** Preenchido só na resposta de um envio. */
  applications_count: number | null;
}

export interface DocumentsDriveResponse extends DriveLinkResponse {
  /** Arquivos que ainda esperam no banco de dados do site. */
  waiting_count: number;
}

const APPLICATIONS_SHEET_PATH = "/api/v1/admin/selection/sheets";

export function getApplicationsSheet(): Promise<ApplicationsSheetsResponse> {
  return apiRequest<ApplicationsSheetsResponse>(APPLICATIONS_SHEET_PATH, {
    cache: "no-store",
  });
}

/** Vincula a planilha e já envia as inscrições; `null` desfaz o vínculo. */
export function linkApplicationsSheet(
  spreadsheet: string | null,
): Promise<ApplicationsSheetsResponse> {
  return apiRequest<ApplicationsSheetsResponse>(APPLICATIONS_SHEET_PATH, {
    method: "PATCH",
    body: JSON.stringify({ spreadsheet_id: spreadsheet }),
  });
}

export function pushApplicationsSheet(): Promise<ApplicationsSheetsResponse> {
  return apiRequest<ApplicationsSheetsResponse>(
    `${APPLICATIONS_SHEET_PATH}/push`,
    { method: "POST" },
  );
}

const DOCUMENTS_FOLDER_PATH = "/api/v1/admin/enrollments/drive";

export function getDocumentsFolder(): Promise<DocumentsDriveResponse> {
  return apiRequest<DocumentsDriveResponse>(DOCUMENTS_FOLDER_PATH, {
    cache: "no-store",
  });
}

/** Vincula a pasta dos documentos de matrícula; `null` desfaz o vínculo. */
export function linkDocumentsFolder(
  folder: string | null,
): Promise<DocumentsDriveResponse> {
  return apiRequest<DocumentsDriveResponse>(DOCUMENTS_FOLDER_PATH, {
    method: "PATCH",
    body: JSON.stringify({ folder_id: folder }),
  });
}

export function pushWaitingDocuments(): Promise<DocumentsDriveResponse> {
  return apiRequest<DocumentsDriveResponse>(`${DOCUMENTS_FOLDER_PATH}/push`, {
    method: "POST",
  });
}

export type OriginRegion =
  | "centro"
  | "zona-sul"
  | "zona-norte"
  | "zona-sudoeste"
  | "zona-oeste"
  | "baixada"
  | "leste"
  | "interior";

/** Quantos alunos vêm de um lugar, em faixas. A API não publica o número exato. */
export type OriginRange = "1-2" | "3-5" | "6+";

export interface OriginPlace {
  /** Bairro do Rio ou outro município. */
  name: string;
  region: OriginRegion;
  /** Quilômetros a partir do IMPA Tech: x para leste, y para o sul. */
  x: number;
  y: number;
  students: OriginRange;
}

/** De onde vêm os alunos matriculados, na versão que o site publica. */
export interface StudentOrigins {
  edition_code: string;
  rio_neighborhoods: number;
  other_municipalities: number;
  /** Média, em linha reta, até o IMPA Tech. */
  average_km: number;
  /** Da região com mais alunos para a que tem menos; `null` quando são um ou dois. */
  regions: Array<{ region: OriginRegion; students: number | null }>;
  places: OriginPlace[];
}

export interface AdminStudentOrigins {
  edition_id: string;
  edition_code: string;
  classes_started: boolean;
  enrolled: number;
  /** Matriculados cujo lugar não foi reconhecido. */
  unplaced: Array<{
    application_id: string;
    name: string;
    city: string | null;
    neighborhood: string | null;
  }>;
  /** O que o site mostra (ou vai mostrar); `null` com alunos de menos no mapa. */
  preview: StudentOrigins | null;
}

export function getAdminStudentOrigins(): Promise<AdminStudentOrigins> {
  return apiRequest<AdminStudentOrigins>("/api/v1/admin/student-origins", {
    cache: "no-store",
  });
}

export function getExamRequirement(
  editionId: string,
): Promise<ExamRequirementResponse> {
  return apiRequest<ExamRequirementResponse>(
    `/api/v1/admin/selection/editions/${editionId}/exam-requirement`,
    { cache: "no-store" },
  );
}

export function listAdminQuestions(): Promise<AdminExamQuestion[]> {
  return apiRequest<AdminExamQuestion[]>("/api/v1/admin/selection/questions", {
    cache: "no-store",
  });
}

export function createAdminQuestion(
  input: ExamQuestionCreateInput,
): Promise<AdminExamQuestion> {
  return apiRequest<AdminExamQuestion>("/api/v1/admin/selection/questions", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateAdminQuestion(
  questionId: string,
  input: ExamQuestionUpdateInput,
): Promise<AdminExamQuestionUpdateResponse> {
  return apiRequest<AdminExamQuestionUpdateResponse>(
    `/api/v1/admin/selection/questions/${questionId}`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
  );
}

export function deleteAdminQuestion(questionId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/admin/selection/questions/${questionId}`, {
    method: "DELETE",
  });
}

export function getMyExamAttempt(): Promise<ExamAttemptStateResponse> {
  return apiRequest<ExamAttemptStateResponse>("/api/v1/exams/attempts/me", {
    cache: "no-store",
  });
}

export function startOrResumeExam(): Promise<ExamAttemptStateResponse> {
  return apiRequest<ExamAttemptStateResponse>("/api/v1/exams/attempts/start", {
    method: "POST",
  });
}

export function saveExamAnswer(
  questionId: string,
  selectedOption: "A" | "B" | "C" | "D" | "E",
): Promise<ExamAnswerPublic> {
  return apiRequest<ExamAnswerPublic>(
    `/api/v1/exams/attempts/me/answers/${questionId}`,
    {
      method: "PUT",
      body: JSON.stringify({ selected_option: selectedOption }),
    },
  );
}

export function submitExamAttempt(): Promise<ExamAttemptStateResponse> {
  return apiRequest<ExamAttemptStateResponse>("/api/v1/exams/attempts/me/submit", {
    method: "POST",
  });
}

export function getMyEnrollment(): Promise<EnrollmentMeResponse> {
  return apiRequest<EnrollmentMeResponse>("/api/v1/enrollments/me", {
    cache: "no-store",
  });
}

export function uploadEnrollmentDocument(
  docType: EnrollmentDocType,
  file: File,
): Promise<EnrollmentDocumentPublic> {
  const formData = new FormData();
  formData.append("doc_type", docType);
  formData.append("file", file);
  return apiRequest<EnrollmentDocumentPublic>("/api/v1/enrollments/me/documents", {
    method: "POST",
    body: formData,
  });
}

export function getEnrollmentDocumentDownloadUrl(docId: string): string {
  return `${getApiBaseUrl()}/api/v1/enrollments/documents/${docId}/download`;
}

export function listAdminEnrollments(): Promise<AdminEnrollmentsListResponse> {
  return apiRequest<AdminEnrollmentsListResponse>("/api/v1/admin/enrollments", {
    cache: "no-store",
  });
}

export function reviewEnrollmentDocument(
  docId: string,
  input: {
    review_status: "aprovado" | "pendencia_correcao" | "recusado";
    review_note?: string | null;
  },
): Promise<EnrollmentDocumentPublic> {
  return apiRequest<EnrollmentDocumentPublic>(
    `/api/v1/admin/enrollments/documents/${docId}`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
  );
}

export function confirmEnrollment(
  applicationId: string,
): Promise<AdminEnrollmentItem> {
  return apiRequest<AdminEnrollmentItem>(
    `/api/v1/admin/enrollments/${applicationId}/confirm`,
    {
      method: "POST",
    },
  );
}

export function listAcademicCourses(): Promise<AcademicCourseSummary[]> {
  return apiRequest<AcademicCourseSummary[]>("/api/v1/academic/courses", {
    cache: "no-store",
  });
}

export function getCourseRoster(
  courseId: string,
): Promise<CourseRosterResponse> {
  return apiRequest<CourseRosterResponse>(
    `/api/v1/academic/courses/${courseId}/roster`,
    { cache: "no-store" },
  );
}

export function updateCourseConfig(
  courseId: string,
  input: {
    github_path?: string | null;
    sheets_spreadsheet_id?: string | null;
    sheets_tab_name?: string | null;
  },
): Promise<AcademicCourseSummary> {
  return apiRequest<AcademicCourseSummary>(
    `/api/v1/academic/courses/${courseId}`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
  );
}

export function listCourseSessions(
  courseId: string,
): Promise<ClassSessionPublic[]> {
  return apiRequest<ClassSessionPublic[]>(
    `/api/v1/academic/courses/${courseId}/sessions`,
    { cache: "no-store" },
  );
}

export function createClassSession(
  courseId: string,
  input: { session_date: string; topic: string },
): Promise<ClassSessionPublic> {
  return apiRequest<ClassSessionPublic>(
    `/api/v1/academic/courses/${courseId}/sessions`,
    {
      method: "POST",
      body: JSON.stringify(input),
    },
  );
}

export function getSessionAttendance(
  sessionId: string,
): Promise<SessionAttendanceResponse> {
  return apiRequest<SessionAttendanceResponse>(
    `/api/v1/academic/sessions/${sessionId}/attendance`,
    { cache: "no-store" },
  );
}

export function updateSessionAttendance(
  sessionId: string,
  records: Array<{
    student_user_id: string;
    status: AttendanceStatus;
    note?: string | null;
  }>,
): Promise<SessionAttendanceResponse> {
  return apiRequest<SessionAttendanceResponse>(
    `/api/v1/academic/sessions/${sessionId}/attendance`,
    {
      method: "PUT",
      body: JSON.stringify({ records }),
    },
  );
}

/**
 * Abre o QR da aula e devolve os próximos códigos, na ordem.
 *
 * Com `renew`, só continua um QR já aberto: se alguém o fechou, a API responde 409.
 */
export function openSessionQr(
  sessionId: string,
  renew: boolean,
): Promise<{ frames: QRFrame[] }> {
  return apiRequest(
    `/api/v1/academic/sessions/${sessionId}/qr/open`,
    jsonBody("POST", { renew }),
  );
}

export function closeSessionQr(
  sessionId: string,
): Promise<ClassSessionPublic> {
  return apiRequest<ClassSessionPublic>(
    `/api/v1/academic/sessions/${sessionId}/qr/close`,
    { method: "POST" },
  );
}

/** Confirma que o celular é do aluno. Se ele já leu o QR da aula, a presença entra junto. */
export function confirmPhone(phoneId: string): Promise<void> {
  return apiRequest(`/api/v1/academic/phones/${phoneId}/confirm`, {
    method: "POST",
  });
}

/** Recusa um celular à espera ou descadastra um já confirmado. */
export function removePhone(phoneId: string): Promise<void> {
  return apiRequest(`/api/v1/academic/phones/${phoneId}`, {
    method: "DELETE",
  });
}

/**
 * Encerra a chamada. Se a contagem da sala não bate com as presenças, a API responde 409, a
 * menos que `despiteDifference` diga para encerrar assim mesmo.
 */
export function closeClassSession(
  sessionId: string,
  headCount: number | null,
  despiteDifference: boolean,
): Promise<SessionCloseResponse> {
  return apiRequest<SessionCloseResponse>(
    `/api/v1/academic/sessions/${sessionId}/close`,
    jsonBody("POST", {
      head_count: headCount,
      despite_difference: despiteDifference,
    }),
  );
}

export function getMyAttendance(): Promise<StudentAttendanceMeResponse> {
  return apiRequest<StudentAttendanceMeResponse>(
    "/api/v1/academic/attendance/me",
    { cache: "no-store" },
  );
}

export function getCourseGradebook(
  courseId: string,
): Promise<CourseGradebookResponse> {
  return apiRequest<CourseGradebookResponse>(
    `/api/v1/academic/courses/${courseId}/gradebook`,
    { cache: "no-store" },
  );
}

export function createAssessment(
  courseId: string,
  input: {
    title: string;
    kind: AssessmentKind;
    weight: number;
    max_score: number;
    question_count: number;
    due_date?: string | null;
    answer_key_url?: string | null;
    answer_key_released: boolean;
  },
): Promise<AssessmentPublic> {
  return apiRequest<AssessmentPublic>(
    `/api/v1/academic/courses/${courseId}/assessments`,
    {
      method: "POST",
      body: JSON.stringify(input),
    },
  );
}

export function updateAssessment(
  assessmentId: string,
  input: {
    title?: string;
    weight?: number;
    max_score?: number;
    question_count?: number;
    due_date?: string | null;
    answer_key_url?: string | null;
    answer_key_released?: boolean;
  },
): Promise<AssessmentPublic> {
  return apiRequest<AssessmentPublic>(
    `/api/v1/academic/assessments/${assessmentId}`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
  );
}

export function upsertAssessmentGrades(
  assessmentId: string,
  grades: Array<{
    student_user_id: string;
    score?: number | null;
    question_scores_json?: Record<string, number>;
    feedback?: string | null;
  }>,
): Promise<CourseGradebookResponse> {
  return apiRequest<CourseGradebookResponse>(
    `/api/v1/academic/assessments/${assessmentId}/grades`,
    {
      method: "PUT",
      body: JSON.stringify({ grades }),
    },
  );
}

export function getMyGrades(): Promise<StudentGradesMeResponse> {
  return apiRequest<StudentGradesMeResponse>("/api/v1/academic/grades/me", {
    cache: "no-store",
  });
}

export function updateCertificatePreference(
  includeCrInCertificate: boolean,
): Promise<StudentGradesMeResponse> {
  return apiRequest<StudentGradesMeResponse>(
    "/api/v1/academic/grades/me/certificate-preference",
    {
      method: "PATCH",
      body: JSON.stringify({
        include_cr_in_certificate: includeCrInCertificate,
      }),
    },
  );
}

export function listCourseMaterials(
  courseId: string,
): Promise<CourseMaterialPublic[]> {
  return apiRequest<CourseMaterialPublic[]>(
    `/api/v1/academic/courses/${courseId}/materials`,
    { cache: "no-store" },
  );
}

export function createCourseMaterial(
  courseId: string,
  input: {
    title: string;
    category: MaterialCategory;
    github_path?: string | null;
    external_url: string;
    is_released?: boolean;
  },
): Promise<CourseMaterialPublic> {
  return apiRequest<CourseMaterialPublic>(
    `/api/v1/academic/courses/${courseId}/materials`,
    {
      method: "POST",
      body: JSON.stringify(input),
    },
  );
}

export function updateCourseMaterial(
  materialId: string,
  input: {
    title?: string;
    category?: MaterialCategory;
    github_path?: string | null;
    external_url?: string;
    is_released?: boolean;
  },
): Promise<CourseMaterialPublic> {
  return apiRequest<CourseMaterialPublic>(
    `/api/v1/academic/materials/${materialId}`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
  );
}

export function deleteCourseMaterial(materialId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/academic/materials/${materialId}`, {
    method: "DELETE",
  });
}

export function getSheetsStatus(): Promise<SheetsStatusResponse> {
  return apiRequest<SheetsStatusResponse>("/api/v1/academic/sheets/status", {
    cache: "no-store",
  });
}

export function getCourseSheetsCsvUrl(courseId: string): string {
  return `${getApiBaseUrl()}/api/v1/academic/courses/${courseId}/sheets/export.csv`;
}

export function pushCourseToSheets(
  courseId: string,
): Promise<SheetsPushResponse> {
  return apiRequest<SheetsPushResponse>(
    `/api/v1/academic/courses/${courseId}/sheets/push`,
    { method: "POST" },
  );
}

export function previewCourseSheetsPull(
  courseId: string,
  input: { source: "google_sheets" | "csv"; csv_content?: string },
): Promise<SheetsPullPreviewResponse> {
  return apiRequest<SheetsPullPreviewResponse>(
    `/api/v1/academic/courses/${courseId}/sheets/pull-preview`,
    {
      method: "POST",
      body: JSON.stringify(input),
    },
  );
}

export function applyCourseSheetsPull(
  courseId: string,
  changes: Array<{
    student_user_id: string;
    assessment_id: string;
    new_score: number;
  }>,
): Promise<SheetsPullApplyResponse> {
  return apiRequest<SheetsPullApplyResponse>(
    `/api/v1/academic/courses/${courseId}/sheets/pull-apply`,
    {
      method: "POST",
      body: JSON.stringify({ changes }),
    },
  );
}

// --- Perfis da página Equipe -----------------------------------------------------

export type TeamSection =
  | "coordenacao"
  | "professores"
  | "organizacao"
  | "fundadores"
  | "ex_membros";

export type TeamProfileStatus = "pendente" | "publicado" | "oculto";

export type TeamPhotoKind = "institucional" | "livre";

export interface TeamProfilePublic {
  slug: string;
  display_name: string;
  section: TeamSection;
  headline: string;
  roles: string[];
  periods: string[];
  axioma_bio: string;
  current_bio: string;
  portfolio_url: string | null;
  photo_institutional_path: string | null;
  photo_casual_path: string | null;
  updated_at: string;
}

export interface TeamPhotoAdmin {
  id: string;
  kind: TeamPhotoKind;
  width: number;
  height: number;
  size_bytes: number;
  sha256: string;
  created_at: string;
  admin_path: string;
}

export interface TeamSubmissionAdmin {
  id: string;
  response_id: string;
  submitted_at: string;
  respondent_email: string | null;
  answers: Record<string, unknown>;
  has_photo_institutional: boolean;
  has_photo_casual: boolean;
  applied_at: string | null;
}

export interface TeamProfileAdmin {
  id: string;
  slug: string;
  display_name: string;
  contact_email: string | null;
  section: TeamSection;
  headline: string;
  roles: string[];
  periods: string[];
  axioma_bio: string;
  current_bio: string;
  portfolio_url: string | null;
  status: TeamProfileStatus;
  display_order: number;
  consent_at: string | null;
  published_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
  photos: TeamPhotoAdmin[];
  pending_submissions: number;
}

export interface TeamProfileAdminDetail extends TeamProfileAdmin {
  submissions: TeamSubmissionAdmin[];
}

export interface TeamProfilesListResponse {
  total: number;
  items: TeamProfileAdmin[];
}

export interface TeamProfileUpdateInput {
  display_name?: string;
  section?: TeamSection;
  headline?: string;
  roles?: string[];
  periods?: string[];
  axioma_bio?: string;
  current_bio?: string;
  portfolio_url?: string | null;
  display_order?: number;
}

export interface TeamProfileCreateInput extends TeamProfileUpdateInput {
  display_name: string;
  section: TeamSection;
  contact_email?: string | null;
  consent_confirmed: true;
}

export interface TeamImportResult {
  responses_seen: number;
  new_submissions: number;
  created_profiles: number;
  pending_updates: number;
  skipped_duplicates: number;
  skipped_without_consent: number;
  photo_errors: string[];
}

export interface TeamApplyResult {
  profile: TeamProfileAdmin;
  changed_fields: string[];
  photo_errors: string[];
}

export function getTeamPhotoUrl(path: string | null): string | null {
  return path ? `${getApiBaseUrl()}${path}` : null;
}

export function listAdminTeamProfiles(
  status?: TeamProfileStatus,
): Promise<TeamProfilesListResponse> {
  const query = status ? `?status=${status}` : "";
  return apiRequest<TeamProfilesListResponse>(`/api/v1/admin/equipe${query}`, {
    cache: "no-store",
  });
}

export function getAdminTeamProfile(
  profileId: string,
): Promise<TeamProfileAdminDetail> {
  return apiRequest<TeamProfileAdminDetail>(`/api/v1/admin/equipe/${profileId}`, {
    cache: "no-store",
  });
}

export function createAdminTeamProfile(
  input: TeamProfileCreateInput,
): Promise<TeamProfileAdminDetail> {
  return apiRequest<TeamProfileAdminDetail>("/api/v1/admin/equipe", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateAdminTeamProfile(
  profileId: string,
  input: TeamProfileUpdateInput,
): Promise<TeamProfileAdminDetail> {
  return apiRequest<TeamProfileAdminDetail>(`/api/v1/admin/equipe/${profileId}`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function setTeamProfileVisibility(
  profileId: string,
  action: "publicar" | "ocultar",
): Promise<TeamProfileAdminDetail> {
  return apiRequest<TeamProfileAdminDetail>(
    `/api/v1/admin/equipe/${profileId}/${action}`,
    { method: "POST" },
  );
}

export function deleteAdminTeamProfile(profileId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/admin/equipe/${profileId}`, {
    method: "DELETE",
  });
}

export function uploadTeamProfilePhoto(
  profileId: string,
  kind: TeamPhotoKind,
  file: File,
): Promise<TeamProfileAdminDetail> {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest<TeamProfileAdminDetail>(
    `/api/v1/admin/equipe/${profileId}/fotos/${kind}`,
    { method: "PUT", body: formData },
  );
}

export function deleteTeamProfilePhoto(
  profileId: string,
  kind: TeamPhotoKind,
): Promise<TeamProfileAdminDetail> {
  return apiRequest<TeamProfileAdminDetail>(
    `/api/v1/admin/equipe/${profileId}/fotos/${kind}`,
    { method: "DELETE" },
  );
}

export function applyTeamSubmission(submissionId: string): Promise<TeamApplyResult> {
  return apiRequest<TeamApplyResult>(
    `/api/v1/admin/equipe/envios/${submissionId}/aplicar`,
    { method: "POST" },
  );
}

/** Busca no formulário as fotos que faltam no perfil (só preenche posições vazias). */
export function fetchTeamProfileFormPhotos(profileId: string): Promise<TeamApplyResult> {
  return apiRequest<TeamApplyResult>(
    `/api/v1/admin/equipe/${profileId}/fotos/formulario`,
    { method: "POST" },
  );
}

export interface TeamAccountsSyncResult {
  profiles_checked: number;
  created_active: number;
  created_inactive: number;
  already_exists: number;
  skipped: number;
}

export function importTeamFormResponses(): Promise<TeamImportResult> {
  return apiRequest<TeamImportResult>("/api/v1/admin/equipe/importar", {
    method: "POST",
  });
}

export function syncTeamProfileAccounts(): Promise<TeamAccountsSyncResult> {
  return apiRequest<TeamAccountsSyncResult>(
    "/api/v1/admin/equipe/sincronizar-contas",
    { method: "POST" },
  );
}

// --- Bloco 3A: Tarefas da Equipe e Horas de Extensão -----------------------------

export type TaskCategory =
  | "aulas_ementas"
  | "avaliacoes"
  | "captacao_divulgacao"
  | "administrativo_cie"
  | "tech_plataforma"
  | "acompanhamento";

export type TaskStatus = "a_fazer" | "em_andamento" | "revisao" | "concluido";

export type TaskPriority = "baixa" | "media" | "alta";

export type ExtensionActivityCategory =
  | "aula"
  | "monitoria"
  | "preparacao"
  | "reuniao"
  | "administrativo"
  | "divulgacao"
  | "tech"
  | "acompanhamento";

export interface StaffMemberSummary {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
}

export interface TeamTaskPublic {
  id: string;
  edition_id: string;
  edition_code: string;
  title: string;
  description: string;
  category: TaskCategory;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  external_url: string | null;
  created_by_id: string | null;
  created_by_name: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  assignees: StaffMemberSummary[];
  logged_hours_total: number;
}

export interface TeamTasksListResponse {
  total: number;
  items: TeamTaskPublic[];
}

export interface TeamTaskCreateInput {
  edition_id?: string | null;
  title: string;
  description?: string;
  category: TaskCategory;
  priority?: TaskPriority;
  status?: TaskStatus;
  due_date?: string | null;
  external_url?: string | null;
  assignee_ids?: string[];
}

export interface TeamTaskUpdateInput {
  title?: string;
  description?: string;
  category?: TaskCategory;
  status?: TaskStatus;
  priority?: TaskPriority;
  due_date?: string | null;
  external_url?: string | null;
  assignee_ids?: string[];
}

export interface ExtensionHourPublic {
  id: string;
  edition_id: string;
  edition_code: string;
  member_id: string;
  member_name: string;
  member_email: string;
  member_is_active: boolean;
  task_id: string | null;
  task_title: string | null;
  category: ExtensionActivityCategory;
  hours: number;
  activity_date: string;
  notes: string;
  recorded_by_id: string | null;
  created_at: string;
}

export interface ExtensionHoursListResponse {
  total: number;
  total_hours: number;
  items: ExtensionHourPublic[];
}

export interface ExtensionHourCreateInput {
  edition_id?: string | null;
  member_id?: string | null;
  task_id?: string | null;
  category: ExtensionActivityCategory;
  hours: number;
  activity_date: string;
  notes?: string;
}

export interface MemberHoursSummary {
  member_id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  total_hours: number;
  entries_count: number;
  by_category: Record<string, number>;
}

export interface CategoryHoursSummary {
  category: ExtensionActivityCategory;
  total_hours: number;
  entries_count: number;
}

export interface ExtensionHoursSummaryResponse {
  edition_id: string | null;
  edition_code: string | null;
  total_hours: number;
  entries_count: number;
  by_member: MemberHoursSummary[];
  by_category: CategoryHoursSummary[];
}

export function listTaskStaffMembers(): Promise<StaffMemberSummary[]> {
  return apiRequest<StaffMemberSummary[]>("/api/v1/tasks/members", {
    cache: "no-store",
  });
}

export function listTeamTasks(params?: {
  edition_id?: string;
  status?: TaskStatus;
  category?: TaskCategory;
  assignee_id?: string;
  only_mine?: boolean;
  include_completed?: boolean;
}): Promise<TeamTasksListResponse> {
  const search = new URLSearchParams();
  if (params?.edition_id) search.set("edition_id", params.edition_id);
  if (params?.status) search.set("status", params.status);
  if (params?.category) search.set("category", params.category);
  if (params?.assignee_id) search.set("assignee_id", params.assignee_id);
  if (params?.only_mine) search.set("only_mine", "true");
  if (params?.include_completed === false) {
    search.set("include_completed", "false");
  }
  const qs = search.toString();
  return apiRequest<TeamTasksListResponse>(
    `/api/v1/tasks${qs ? `?${qs}` : ""}`,
    { cache: "no-store" },
  );
}

export function createTeamTask(
  input: TeamTaskCreateInput,
): Promise<TeamTaskPublic> {
  return apiRequest<TeamTaskPublic>("/api/v1/tasks", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateTeamTask(
  taskId: string,
  input: TeamTaskUpdateInput,
): Promise<TeamTaskPublic> {
  return apiRequest<TeamTaskPublic>(`/api/v1/tasks/${taskId}`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function deleteTeamTask(taskId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/tasks/${taskId}`, {
    method: "DELETE",
  });
}

export function listExtensionHours(params?: {
  edition_id?: string;
  member_id?: string;
  category?: ExtensionActivityCategory;
  task_id?: string;
  date_from?: string;
  date_to?: string;
}): Promise<ExtensionHoursListResponse> {
  const search = new URLSearchParams();
  if (params?.edition_id) search.set("edition_id", params.edition_id);
  if (params?.member_id) search.set("member_id", params.member_id);
  if (params?.category) search.set("category", params.category);
  if (params?.task_id) search.set("task_id", params.task_id);
  if (params?.date_from) search.set("date_from", params.date_from);
  if (params?.date_to) search.set("date_to", params.date_to);
  const qs = search.toString();
  return apiRequest<ExtensionHoursListResponse>(
    `/api/v1/extension-hours${qs ? `?${qs}` : ""}`,
    { cache: "no-store" },
  );
}

export function createExtensionHour(
  input: ExtensionHourCreateInput,
): Promise<ExtensionHourPublic> {
  return apiRequest<ExtensionHourPublic>("/api/v1/extension-hours", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function deleteExtensionHour(entryId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/extension-hours/${entryId}`, {
    method: "DELETE",
  });
}

export function getExtensionHoursSummary(params?: {
  edition_id?: string;
  all_editions?: boolean;
}): Promise<ExtensionHoursSummaryResponse> {
  const search = new URLSearchParams();
  if (params?.edition_id) search.set("edition_id", params.edition_id);
  if (params?.all_editions) search.set("all_editions", "true");
  const qs = search.toString();
  return apiRequest<ExtensionHoursSummaryResponse>(
    `/api/v1/extension-hours/summary${qs ? `?${qs}` : ""}`,
    { cache: "no-store" },
  );
}

export function getExtensionHoursCsvUrl(params?: {
  edition_id?: string;
  member_id?: string;
  category?: ExtensionActivityCategory;
  all_editions?: boolean;
}): string {
  const search = new URLSearchParams();
  if (params?.edition_id) search.set("edition_id", params.edition_id);
  if (params?.member_id) search.set("member_id", params.member_id);
  if (params?.category) search.set("category", params.category);
  if (params?.all_editions) search.set("all_editions", "true");
  const qs = search.toString();
  return `${getApiBaseUrl()}/api/v1/extension-hours/export.csv${qs ? `?${qs}` : ""}`;
}

export interface ExtensionHoursSheetsStatusResponse {
  edition_id: string;
  edition_code: string;
  configured: boolean;
  service_account_email: string | null;
  spreadsheet_id: string | null;
  spreadsheet_url: string | null;
  tab_name: string;
  summary_tab_name: string;
  last_synced_at: string | null;
}

export interface ExtensionHoursSheetsConfigRequest {
  spreadsheet_id?: string | null;
  tab_name?: string | null;
}

export interface ExtensionHoursSheetsPushResponse {
  edition_id: string;
  edition_code: string;
  members_count: number;
  entries_count: number;
  rows_written: number;
  main_tab_name: string;
  summary_tab_name: string;
  service_account_email: string;
  last_synced_at: string;
}

export function getExtensionHoursSheetsStatus(
  editionId?: string,
): Promise<ExtensionHoursSheetsStatusResponse> {
  const qs = editionId ? `?edition_id=${encodeURIComponent(editionId)}` : "";
  return apiRequest<ExtensionHoursSheetsStatusResponse>(
    `/api/v1/extension-hours/sheets${qs}`,
    { cache: "no-store" },
  );
}

export function updateExtensionHoursSheetsConfig(
  payload: ExtensionHoursSheetsConfigRequest,
  editionId?: string,
): Promise<ExtensionHoursSheetsStatusResponse> {
  const qs = editionId ? `?edition_id=${encodeURIComponent(editionId)}` : "";
  return apiRequest<ExtensionHoursSheetsStatusResponse>(
    `/api/v1/extension-hours/sheets${qs}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
}

export function pushExtensionHoursToSheets(
  editionId?: string,
): Promise<ExtensionHoursSheetsPushResponse> {
  const qs = editionId ? `?edition_id=${encodeURIComponent(editionId)}` : "";
  return apiRequest<ExtensionHoursSheetsPushResponse>(
    `/api/v1/extension-hours/sheets/push${qs}`,
    { method: "POST" },
  );
}

export interface DashboardEditionOption {
  id: string;
  code: string;
  title: string;
  status: string;
}

export interface DashboardCourseOption {
  id: string;
  slug: string;
  name: string;
  modality: string;
}

export interface DashboardKpis {
  total_applicants: number;
  total_convoked: number;
  total_enrolled: number;
  total_dropouts_explicit: number;
  eligible_certificate_count: number;
  dropout_alert_count: number;
  attendance_rate_pct: number;
  grade_average: number | null;
  grade_median: number | null;
  grade_stddev: number | null;
  total_extension_hours: number;
  tasks_open: number;
  tasks_completed: number;
  tasks_overdue: number;
}

export interface GradeBucket {
  label: string;
  min_inclusive: number;
  max_inclusive: number;
  count: number;
  pct: number;
}

export interface GradeDistributionPanel {
  sample_size: number;
  mean: number | null;
  median: number | null;
  stddev: number | null;
  u_shape_alert: boolean;
  buckets: GradeBucket[];
  // Há notas, mas de menos de 5 alunos: a API oculta média, mediana, desvio e faixas.
  suppressed?: boolean;
}

export interface AttendanceSessionPoint {
  session_date: string;
  course_id: string;
  course_slug: string;
  course_name: string;
  present_count: number;
  justified_count: number;
  absent_count: number;
  total_records: number;
  attendance_pct: number;
}

export interface CourseAttendanceBreakdown {
  course_id: string;
  course_slug: string;
  course_name: string;
  modality: string;
  enrolled_count: number;
  sessions_held: number;
  attendance_rate_pct: number;
  eligible_count: number;
  dropout_alert_count: number;
}

export interface AttendanceEvolutionPanel {
  threshold_pct: number;
  sessions_held: number;
  eligible_count: number;
  dropout_alert_count: number;
  by_session: AttendanceSessionPoint[];
  by_course: CourseAttendanceBreakdown[];
}

export interface FunnelStage {
  key: string;
  label: string;
  count: number;
  pct_of_applicants: number;
}

export interface DemographicSlice {
  key: string;
  label: string;
  count: number;
  pct: number;
}

export interface FunnelAndDemographicsPanel {
  stages: FunnelStage[];
  school_type: DemographicSlice[];
  grade_level: DemographicSlice[];
  entry_type: DemographicSlice[];
  // Menos de 5 alunos no recorte: a API devolve os recortes demográficos vazios.
  demographics_suppressed?: boolean;
}

export interface ExtensionMemberHoursItem {
  member_user_id: string;
  member_name: string;
  role: UserRole;
  is_active: boolean;
  total_hours: number;
  logs_count: number;
}

export interface ExtensionCategoryHoursItem {
  category: string;
  label: string;
  total_hours: number;
  pct: number;
  logs_count: number;
}

export interface ExtensionHoursPanel {
  total_hours: number;
  total_logs: number;
  active_members_count: number;
  by_member: ExtensionMemberHoursItem[];
  by_category: ExtensionCategoryHoursItem[];
}

export interface EditionComparisonItem {
  edition_id: string;
  code: string;
  title: string;
  status: string;
  applicants_count: number;
  enrolled_count: number;
  eligible_count: number;
  retention_pct: number;
  avg_grade: number | null;
  total_extension_hours: number;
}

export interface DashboardAnalyticsResponse {
  edition: DashboardEditionOption;
  editions: DashboardEditionOption[];
  courses: DashboardCourseOption[];
  selected_course_id: string | null;
  selected_modality: CourseModality | null;
  kpis: DashboardKpis;
  grades: GradeDistributionPanel;
  attendance: AttendanceEvolutionPanel;
  funnel: FunnelAndDemographicsPanel;
  extension_hours: ExtensionHoursPanel;
  editions_comparison: EditionComparisonItem[];
}

export interface AuditLogPublic {
  id: string;
  actor_id: string | null;
  actor_name: string | null;
  actor_email: string | null;
  actor_role: UserRole | null;
  channel: string;
  action: string;
  target: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface AuditLogsListResponse {
  items: AuditLogPublic[];
  total: number;
  limit: number;
  offset: number;
  available_channels: string[];
  available_actions: string[];
}

export function getDashboardAnalytics(params?: {
  edition_id?: string;
  modality?: CourseModality | "";
  course_id?: string;
}): Promise<DashboardAnalyticsResponse> {
  const search = new URLSearchParams();
  if (params?.edition_id) search.set("edition_id", params.edition_id);
  if (params?.modality) search.set("modality", params.modality);
  if (params?.course_id) search.set("course_id", params.course_id);
  const qs = search.toString();
  return apiRequest<DashboardAnalyticsResponse>(
    `/api/v1/analytics/dashboard${qs ? `?${qs}` : ""}`,
  );
}

export function getInstitutionalReportCsvUrl(params?: {
  edition_id?: string;
  modality?: CourseModality | "";
  course_id?: string;
}): string {
  const search = new URLSearchParams();
  if (params?.edition_id) search.set("edition_id", params.edition_id);
  if (params?.modality) search.set("modality", params.modality);
  if (params?.course_id) search.set("course_id", params.course_id);
  const qs = search.toString();
  return `${getApiBaseUrl()}/api/v1/analytics/report.csv${qs ? `?${qs}` : ""}`;
}

export function listAdminAuditLogs(params?: {
  channel?: string;
  action?: string;
  actor_id?: string;
  limit?: number;
  offset?: number;
}): Promise<AuditLogsListResponse> {
  const search = new URLSearchParams();
  if (params?.channel) search.set("channel", params.channel);
  if (params?.action) search.set("action", params.action);
  if (params?.actor_id) search.set("actor_id", params.actor_id);
  if (typeof params?.limit === "number") search.set("limit", String(params.limit));
  if (typeof params?.offset === "number") search.set("offset", String(params.offset));
  const qs = search.toString();
  return apiRequest<AuditLogsListResponse>(
    `/api/v1/admin/audit-logs${qs ? `?${qs}` : ""}`,
  );
}

export type ApiKeyScope = "read_only" | "read_write";

export interface ApiKeyPublic {
  id: string;
  user_id: string;
  owner_name: string;
  owner_email: string;
  owner_role: UserRole;
  name: string;
  key_prefix: string;
  scope: ApiKeyScope;
  is_revoked: boolean;
  revoked_at: string | null;
  expires_at: string | null;
  last_used_at: string | null;
  created_at: string;
  // Registro de uso e alertas de anomalia (visíveis ao dono da chave e ao ADM).
  last_used_ip: string | null;
  last_used_user_agent: string | null;
  use_count: number;
  origin_count: number;
  anomaly_count: number;
  last_anomaly_at: string | null;
  last_anomaly_kind: string | null;
  revoked_reason: string | null;
}

export interface ApiKeyOriginItem {
  ip: string;
  network: string;
  user_agent: string;
  request_count: number;
  first_seen_at: string;
  last_seen_at: string;
}

export interface ApiKeyAlertItem {
  created_at: string;
  kinds: string[];
  ip: string;
  user_agent: string;
  action_taken: string;
}

export interface ApiKeyUsageResponse {
  api_key: ApiKeyPublic;
  origins: ApiKeyOriginItem[];
  alerts: ApiKeyAlertItem[];
}

export interface ApiKeyRevokeAllResponse {
  revoked_count: number;
}

export interface ApiKeyCreateRequest {
  name: string;
  scope: ApiKeyScope;
  /** De 1 a 365. Toda chave nova tem prazo; a API recusa `null`. */
  expires_in_days: number;
}

export interface ApiKeyCreateResponse {
  api_key: ApiKeyPublic;
  plain_key: string;
}

export interface ApiKeyListResponse {
  items: ApiKeyPublic[];
  can_manage_all: boolean;
}

export function listApiKeys(allUsers = false): Promise<ApiKeyListResponse> {
  // Sem cache: uma chave revogada não pode continuar aparecendo como ativa.
  return apiRequest<ApiKeyListResponse>(
    `/api/v1/api-keys${allUsers ? "?all_users=true" : ""}`,
    { cache: "no-store" },
  );
}

export function getApiKeyUsage(keyId: string): Promise<ApiKeyUsageResponse> {
  return apiRequest<ApiKeyUsageResponse>(`/api/v1/api-keys/${keyId}/usage`, {
    cache: "no-store",
  });
}

/**
 * Revogação em massa. Sem argumentos, revoga as chaves de quem chama. O ADM pode
 * revogar as de uma pessoa (`userId`) ou as de toda a equipe (`allUsers`).
 */
export function revokeAllApiKeys(
  options: { allUsers?: boolean; userId?: string } = {},
): Promise<ApiKeyRevokeAllResponse> {
  return apiRequest<ApiKeyRevokeAllResponse>("/api/v1/api-keys/revoke-all", {
    method: "POST",
    body: JSON.stringify({
      all_users: options.allUsers ?? false,
      user_id: options.userId ?? null,
    }),
  });
}

export function createApiKey(
  payload: ApiKeyCreateRequest,
): Promise<ApiKeyCreateResponse> {
  return apiRequest<ApiKeyCreateResponse>("/api/v1/api-keys", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function revokeApiKey(keyId: string): Promise<ApiKeyPublic> {
  return apiRequest<ApiKeyPublic>(`/api/v1/api-keys/${keyId}/revoke`, {
    method: "POST",
  });
}

/** "/*" é o site inteiro, menu incluído (app/api/revalidate). */
export type RevalidatablePublicPath =
  | "/equipe"
  | "/"
  | "/selecao"
  | "/postulado"
  | `/postulado/${string}`
  | "/*";

export async function revalidatePublicPaths(
  paths: RevalidatablePublicPath[],
): Promise<void> {
  await fetch("/api/revalidate", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ paths }),
  }).catch(() => undefined);
}
