"use client";

import { useCallback, useRef, useState } from "react";
import {
  errorText,
  getSessionAttendance,
  updateSessionAttendance,
  type AttendanceStatus,
  type SessionAttendanceResponse,
} from "@/lib/api";
import { useLive } from "@/lib/use-live";
import { useLoaded } from "@/lib/use-loaded";

function withMarks(
  roll: SessionAttendanceResponse,
  studentIds: string[],
  status: AttendanceStatus,
): SessionAttendanceResponse {
  const rows = roll.rows.map((row) =>
    studentIds.includes(row.student_user_id) && row.status !== status
      ? {
          ...row,
          status,
          method: "manual" as const,
          marked_at: new Date().toISOString(),
          refused_checkin_at: null,
        }
      : row,
  );
  return { ...roll, rows };
}

/**
 * A chamada de uma aula: uma lista só para o que os alunos marcam pelo celular e o que a
 * equipe lança à mão. Com a chamada aberta, ela se atualiza sozinha.
 */
export function useRoll(sessionId: string) {
  const load = useCallback(() => getSessionAttendance(sessionId), [sessionId]);
  const { data: roll, setData, errorMessage, reload } = useLoaded(load);
  const [markError, setMarkError] = useState<string | null>(null);

  // Um lançamento aparece na hora e vai para a API em fila. Enquanto a fila anda, o que chega
  // da API está atrasado em relação à tela.
  const queue = useRef(Promise.resolve());
  const queued = useRef(0);
  const marksMade = useRef(0);

  function mark(studentIds: string[], status: AttendanceStatus) {
    marksMade.current += 1;
    queued.current += 1;
    setMarkError(null);
    setData((shown) => shown && withMarks(shown, studentIds, status));
    queue.current = queue.current.then(async () => {
      try {
        const saved = await updateSessionAttendance(
          sessionId,
          studentIds.map((id) => ({ student_user_id: id, status })),
        );
        queued.current -= 1;
        if (queued.current === 0) setData(saved);
      } catch (error) {
        queued.current -= 1;
        setMarkError(`Não ficou salvo. ${errorText(error)}`);
        await reload();
      }
    });
  }

  const lastSeen = useRef("");
  const refresh = useCallback(async () => {
    const marksBefore = marksMade.current;
    let fresh: SessionAttendanceResponse;
    try {
      fresh = await load();
    } catch {
      return false; // A próxima volta tenta de novo.
    }
    if (queued.current > 0 || marksMade.current !== marksBefore) return true;
    const text = JSON.stringify(fresh);
    if (text === lastSeen.current) return false;
    lastSeen.current = text;
    setData(fresh);
    return true;
  }, [load, setData]);
  useLive(refresh, roll?.session.status === "aberta");

  return { roll, mark, markError, errorMessage, reload };
}
