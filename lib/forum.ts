import { apiRequest, jsonBody } from "./api.ts";

/** Fórum de dúvidas de cada turma (api/app/api/v1/forum.py). */

export interface ForumPost {
  id: string;
  body: string;
  author_name: string;
  from_staff: boolean;
  is_mine: boolean;
  created_at: string;
  is_solution: boolean;
  /** Só a equipe recebe mensagens removidas e avisos de alunos. */
  removed: boolean;
  reported: boolean;
}

export interface ForumQuestion {
  id: string;
  title: string;
  author_name: string;
  from_staff: boolean;
  is_mine: boolean;
  created_at: string;
  last_post_at: string;
  replies_count: number;
  solved: boolean;
  /** Chegou resposta, e quem perguntou ainda não abriu a conversa. */
  has_news: boolean;
  removed: boolean;
  reported: boolean;
}

export interface ForumThread {
  course_id: string;
  course_name: string;
  title: string;
  solved: boolean;
  question: ForumPost;
  replies: ForumPost[];
}

const FORUM = "/api/v1/forum";

export async function listForumQuestions(
  courseId: string,
): Promise<ForumQuestion[]> {
  const { questions } = await apiRequest<{ questions: ForumQuestion[] }>(
    `${FORUM}/courses/${courseId}/questions`,
  );
  return questions;
}

export function askForumQuestion(
  courseId: string,
  title: string,
  body: string,
): Promise<ForumThread> {
  return apiRequest(
    `${FORUM}/courses/${courseId}/questions`,
    jsonBody("POST", { title, body }),
  );
}

export function readForumThread(questionId: string): Promise<ForumThread> {
  return apiRequest(`${FORUM}/questions/${questionId}`);
}

export function replyToForumQuestion(
  questionId: string,
  body: string,
): Promise<ForumThread> {
  return apiRequest(
    `${FORUM}/questions/${questionId}/replies`,
    jsonBody("POST", { body }),
  );
}

export function markForumSolution(
  postId: string,
  isSolution: boolean,
): Promise<ForumThread> {
  return apiRequest(
    `${FORUM}/posts/${postId}/solution`,
    jsonBody("PUT", { is_solution: isSolution }),
  );
}

export function setForumPostRemoved(
  postId: string,
  removed: boolean,
): Promise<void> {
  return apiRequest(
    `${FORUM}/posts/${postId}/removal`,
    jsonBody("PUT", { removed }),
  );
}

export function setForumPostReported(
  postId: string,
  reported: boolean,
): Promise<void> {
  return apiRequest(
    `${FORUM}/posts/${postId}/report`,
    jsonBody("PUT", { reported }),
  );
}
