import type { CheckinResult, RoomScan } from "./checkin.ts";

/**
 * O que a página da presença lembra depois de uma recarga ou da ida ao login.
 *
 * O navegador pode recusar o armazenamento. Sem ele, a pessoa lê o QR de novo.
 */

export type SavedStep =
  | { name: "lido"; scan: RoomScan }
  | { name: "marcado"; result: CheckinResult };

const STEP_KEY = "axioma:presenca";
const PHONE_KEY = "axioma:celular-cadastrado";

// Os mesmos prazos dos bilhetes da API (api/app/services/passkeys.py).
const STEP_LASTS_MS = { lido: 10 * 60_000, marcado: 30 * 60_000 };

/** Vale só nesta aba. */
export function saveStep(step: SavedStep | null): void {
  try {
    if (step) {
      const saved = { step, at: Date.now() };
      sessionStorage.setItem(STEP_KEY, JSON.stringify(saved));
    } else {
      sessionStorage.removeItem(STEP_KEY);
    }
  } catch {}
}

export function savedStep(): SavedStep | null {
  try {
    const { step, at } = JSON.parse(sessionStorage.getItem(STEP_KEY) ?? "") as {
      step: SavedStep;
      at: number;
    };
    return Date.now() - at < STEP_LASTS_MS[step.name] ? step : null;
  } catch {
    return null;
  }
}

/** Este celular já foi cadastrado: da próxima vez, a página abre direto na confirmação. */
export function rememberPhone(): void {
  try {
    localStorage.setItem(PHONE_KEY, "1");
  } catch {}
}

export function phoneIsRemembered(): boolean {
  try {
    return localStorage.getItem(PHONE_KEY) !== null;
  } catch {
    return false;
  }
}
