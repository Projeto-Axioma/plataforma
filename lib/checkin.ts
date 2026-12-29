import {
  browserSupportsWebAuthn,
  platformAuthenticatorIsAvailable,
  startAuthentication,
  startRegistration,
  type AuthenticationResponseJSON,
  type PublicKeyCredentialCreationOptionsJSON,
  type PublicKeyCredentialRequestOptionsJSON,
  type RegistrationResponseJSON,
} from "@simplewebauthn/browser";
import { apiRequest, ApiError, errorText, jsonBody } from "./api.ts";

/**
 * Presença marcada pelo celular do aluno (api/app/api/v1/checkin.py).
 *
 * O celular guarda uma passkey deste site e assina com ela depois que o dono o desbloqueia.
 * A digital, o rosto e a senha da tela não chegam ao site.
 */

/** O QR da sala, já lido: dá dez minutos para marcar a presença. */
export interface RoomScan {
  course_name: string;
  topic: string;
  ticket: string;
  options: PublicKeyCredentialRequestOptionsJSON;
}

export interface CheckinResult {
  /** "aguardando": falta a equipe confirmar que o celular é do aluno. */
  status: "presente" | "aguardando";
  student_name: string;
  course_name: string;
  /** Com ele a página acompanha a confirmação, mesmo sem login. */
  receipt: string;
}

export interface RegisteredPhone {
  label: string;
  registered_at: string;
}

export interface MyPhones {
  confirmed: RegisteredPhone | null;
  waiting: RegisteredPhone | null;
}

const PATH = "/api/v1/checkin";

export function scanRoomCode(code: string): Promise<RoomScan> {
  return apiRequest(`${PATH}/scan`, jsonBody("POST", { code }));
}

/** Pede ao celular para assinar a presença. Precisa vir de um toque da pessoa. */
export async function checkIn(scan: RoomScan): Promise<CheckinResult> {
  const credential: AuthenticationResponseJSON = await startAuthentication({
    optionsJSON: scan.options,
  });
  return apiRequest(PATH, jsonBody("POST", { ticket: scan.ticket, credential }));
}

/** Se a equipe já confirmou o celular que espera. */
export function followCheckin(receipt: string): Promise<CheckinResult> {
  return apiRequest(`${PATH}/status`, jsonBody("POST", { ticket: receipt }));
}

export function getMyPhones(): Promise<MyPhones> {
  return apiRequest(`${PATH}/phone`, { cache: "no-store" });
}

/** Cria a chave deste celular e o cadastra. Precisa vir de um toque da pessoa. */
export async function registerThisPhone(): Promise<MyPhones> {
  const { ticket, options } = await apiRequest<{
    ticket: string;
    options: PublicKeyCredentialCreationOptionsJSON;
  }>(`${PATH}/phone/options`, { method: "POST" });
  const credential: RegistrationResponseJSON = await startRegistration({
    optionsJSON: options,
  });
  return apiRequest(`${PATH}/phone`, jsonBody("POST", { ticket, credential }));
}

/** Põe o celular recém-cadastrado à espera da equipe na aula do QR lido. */
export function waitWithNewPhone(scan: RoomScan): Promise<CheckinResult> {
  return apiRequest(
    `${PATH}/phone/waiting`,
    jsonBody("POST", { ticket: scan.ticket }),
  );
}

/** O que dizer quando o cadastro ou a assinatura falha, no celular ou no site. */
export function phoneErrorText(error: unknown): string {
  if (error instanceof ApiError) return errorText(error);
  const name = error instanceof Error ? error.name : "";
  if (name === "InvalidStateError") {
    return "Este celular já está cadastrado, por você ou por um colega de turma. Se for seu, é só confirmar a presença. Se não for, fale com a equipe.";
  }
  if (name === "NotAllowedError") {
    return "O celular não confirmou. Tente de novo e aceite o pedido da digital, do rosto ou da senha da tela.";
  }
  return "Este celular não conseguiu confirmar. A equipe pode marcar sua presença à mão.";
}

export type PhoneSupport = "ok" | "computador" | "navegador" | "sem_bloqueio";

/** Se este aparelho consegue marcar presença e, se não, o motivo. */
export async function phoneSupport(): Promise<PhoneSupport> {
  const { userAgent, maxTouchPoints } = navigator;
  // O iPad se apresenta como Mac, mas só ele tem tela de toque.
  const handheld =
    /Android|iPhone|iPad/.test(userAgent) ||
    (userAgent.includes("Macintosh") && maxTouchPoints > 1);
  if (!handheld) return "computador";
  if (!browserSupportsWebAuthn()) return "navegador";
  return (await platformAuthenticatorIsAvailable()) ? "ok" : "sem_bloqueio";
}
