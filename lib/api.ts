export type UserRole = "ADM" | "SUPERVISOR" | "MEMBRO" | "ALUNO" | "PUBLICO";

export type AuthProviderKind = "local" | "google";

export type CourseModality = "minicurso" | "extensivo";

export type SchoolType = "publica" | "privada";

export type GradeLevel = "9_ef" | "1_em" | "2_em" | "3_em";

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

export interface PasswordResetRequestResponse {
  message: string;
  dev_reset_token: string | null;
}

export interface AdminUsersListResponse {
  total: number;
  items: AuthUser[];
}

export interface EditionPublic {
  id: string;
  code: string;
  title: string;
  status: string;
  minicursos_vacancies: number;
  extensivo_vacancies_each: number;
  registration_open: boolean;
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

export interface SelectionCurrentResponse {
  edition: EditionPublic;
  courses: CoursePublic[];
  published_questions_count: number;
  total_exam_points: number;
}

export interface ApplicationCreateInput {
  modality: CourseModality;
  is_returning_student: boolean;
  first_choice_course_id?: string | null;
  second_choice_course_id?: string | null;
  school_name: string;
  school_type: SchoolType;
  grade_level: GradeLevel;
  birth_date: string;
  guardian_name?: string | null;
  guardian_email?: string | null;
  previous_edition_note?: string | null;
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
  first_choice_name: string | null;
  second_choice_name: string | null;
  assigned_course_name: string | null;
  school_name: string;
  school_type: SchoolType;
  grade_level: GradeLevel;
  birth_date: string;
  guardian_name: string | null;
  guardian_email: string | null;
  previous_edition_note: string | null;
  status: ApplicationStatus;
  exam_score: number | null;
  ranking_position: number | null;
  admin_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ApplicationMeResponse {
  application: ApplicationPublic | null;
}

export interface AdminApplicationItem extends ApplicationPublic {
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

export interface RankingRunResponse {
  convocados_minicurso: number;
  convocados_extensivo: number;
  lista_espera: number;
  ties_included: number;
  course_allocations: Record<string, number>;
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
  score: number | null;
}

export interface ExamAttemptStateResponse {
  attempt: ExamAttemptPublic | null;
  questions: CandidateExamQuestion[];
  answers: ExamAnswerPublic[];
  max_score: number;
  remaining_seconds: number;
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

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getApiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:5001").replace(
    /\/+$/,
    "",
  );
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
      return String((first as Record<string, unknown>).msg);
    }
  }
  return fallback;
}

async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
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

export function requestPasswordReset(
  email: string,
): Promise<PasswordResetRequestResponse> {
  return apiRequest<PasswordResetRequestResponse>(
    "/api/v1/auth/password-reset/request",
    {
      method: "POST",
      body: JSON.stringify({ email }),
    },
  );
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

export function listAdminUsers(): Promise<AdminUsersListResponse> {
  return apiRequest<AdminUsersListResponse>("/api/v1/admin/users", {
    cache: "no-store",
  });
}

export function updateAdminUser(
  userId: string,
  input: { role?: UserRole; is_active?: boolean },
): Promise<AuthUser> {
  return apiRequest<AuthUser>(`/api/v1/admin/users/${userId}`, {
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
  },
): Promise<EditionPublic> {
  return apiRequest<EditionPublic>(`/api/v1/admin/selection/editions/${editionId}`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function listAdminApplications(filters?: {
  modality?: CourseModality;
  status?: ApplicationStatus;
  returning_only?: boolean;
}): Promise<AdminApplicationsListResponse> {
  const params = new URLSearchParams();
  if (filters?.modality) params.set("modality", filters.modality);
  if (filters?.status) params.set("status", filters.status);
  if (filters?.returning_only) params.set("returning_only", "true");
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return apiRequest<AdminApplicationsListResponse>(
    `/api/v1/admin/selection/applications${suffix}`,
    { cache: "no-store" },
  );
}

export function updateAdminApplication(
  applicationId: string,
  input: {
    status?: ApplicationStatus;
    assigned_course_id?: string | null;
    admin_notes?: string | null;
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

export function runEditionRanking(
  editionId: string,
  includeTiesAtCutoff = true,
): Promise<RankingRunResponse> {
  return apiRequest<RankingRunResponse>(
    `/api/v1/admin/selection/editions/${editionId}/run-ranking`,
    {
      method: "POST",
      body: JSON.stringify({ include_ties_at_cutoff: includeTiesAtCutoff }),
    },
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
