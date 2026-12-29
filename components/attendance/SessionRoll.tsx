"use client";

import { useState } from "react";
import CloseRoll from "@/components/attendance/CloseRoll";
import DropoutAlerts from "@/components/attendance/DropoutAlerts";
import PhonesToConfirm, {
  type RowWithWaitingPhone,
} from "@/components/attendance/PhonesToConfirm";
import RegisteredPhones from "@/components/attendance/RegisteredPhones";
import RoomQr from "@/components/attendance/RoomQr";
import { useRoll } from "@/components/attendance/use-roll";
import { ParteCarregando } from "@/components/painel/PainelUI";
import { ATTENDANCE_STATUS_META } from "@/lib/academic-labels";
import type {
  AttendanceRowItem,
  AttendanceStatus,
  SessionCloseResponse,
} from "@/lib/api";
import { dateText, dateTimeText } from "@/lib/date-time";
import { countText, listText, numberText } from "@/lib/text";

const CHOICES: AttendanceStatus[] = ["presente", "justificada", "falta"];

/** Chamada de uma aula: QR da sala, celulares, lista e encerramento. */
export default function SessionRoll({
  sessionId,
  courseName,
  onClosed,
}: {
  sessionId: string;
  courseName: string;
  onClosed: () => void;
}) {
  const { roll, mark, markError, errorMessage, reload } = useRoll(sessionId);
  const [showingQr, setShowingQr] = useState(false);
  const [closing, setClosing] = useState(false);
  const [closed, setClosed] = useState<SessionCloseResponse | null>(null);

  if (!roll) {
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;
  }

  const { session, rows } = roll;
  const isOpen = session.status === "aberta";
  const present = rows.filter((row) => row.status === "presente").length;
  const unmarked = rows.filter((row) => row.status === null);
  const withWaitingPhone = rows.filter(
    (row): row is RowWithWaitingPhone => row.waiting_phone !== null,
  );

  function handleClosed(result: SessionCloseResponse) {
    setClosed(result);
    setClosing(false);
    reload();
    onClosed();
  }

  return (
    <div className="space-y-6">
      {withWaitingPhone.length > 0 && (
        <PhonesToConfirm rows={withWaitingPhone} onDone={reload} />
      )}

      {closed && closed.dropout_alerts.length > 0 && (
        <DropoutAlerts alerts={closed.dropout_alerts} courseName={courseName} />
      )}

      <section aria-labelledby="titulo-chamada" className="cartao p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-5">
          <div className="min-w-0 basis-72 grow">
            <h2
              id="titulo-chamada"
              className="font-display text-2xl font-semibold text-text"
            >
              {session.topic}
            </h2>
            <p className="mt-1 text-base text-secondary">
              {dateText(session.session_date)}.{" "}
              {isOpen ? "Chamada aberta" : closedText(closed, session.head_count)}
            </p>
            <p className="mt-4 font-display text-3xl font-semibold text-secondary">
              {present} de {rows.length} presentes
            </p>
            <p className="mt-1 text-base text-text">{rollDetails(rows)}</p>
          </div>
          {isOpen && rows.length > 0 && (
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => setShowingQr(true)}
                className="botao botao-pequeno botao-principal"
              >
                Mostrar o QR Code
              </button>
              <button
                type="button"
                aria-expanded={closing}
                onClick={() => setClosing(!closing)}
                className="botao botao-pequeno botao-contorno"
              >
                Encerrar chamada
              </button>
            </div>
          )}
        </div>

        {closing && (
          <CloseRoll
            sessionId={sessionId}
            unmarked={unmarked.length}
            waitingPhones={
              unmarked.filter((row) => row.waiting_phone?.scanned_here).length
            }
            onClosed={handleClosed}
            onCancel={() => setClosing(false)}
          />
        )}

        {markError && (
          <p role="alert" className="aviso aviso-erro mt-5">
            {markError}
          </p>
        )}

        {rows.length === 0 ? (
          <p className="mt-5 text-base text-text">
            Nenhum aluno matriculado nesta turma ainda.
          </p>
        ) : (
          <>
            <ul className="mt-5 divide-y divide-secondary/15 border-t border-secondary/15">
              {rows.map((row) => (
                <RollRow
                  key={row.student_user_id}
                  row={row}
                  sessionDate={session.session_date}
                  onMark={(status) => mark([row.student_user_id], status)}
                />
              ))}
            </ul>
            {isOpen && unmarked.length > 0 && (
              <button
                type="button"
                onClick={() =>
                  mark(
                    unmarked.map((row) => row.student_user_id),
                    "presente",
                  )
                }
                className="botao-mini botao-contorno mt-4 min-h-11"
              >
                {unmarked.length === 1
                  ? "Marcar presente o aluno sem registro"
                  : `Marcar presentes os ${unmarked.length} sem registro`}
              </button>
            )}
          </>
        )}
      </section>

      <RegisteredPhones rows={rows} onDone={reload} />

      {showingQr && (
        <RoomQr
          sessionId={sessionId}
          courseName={courseName}
          topic={session.topic}
          present={present}
          total={rows.length}
          waitingPhones={withWaitingPhone.length}
          onClose={() => setShowingQr(false)}
        />
      )}
    </div>
  );
}

function closedText(
  closed: SessionCloseResponse | null,
  headCount: number | null,
): string {
  const parts = ["Chamada encerrada"];
  if (headCount !== null) {
    parts.push(`com ${countText(headCount, "aluno contado", "alunos contados")} na sala`);
  }
  if (closed && closed.absentees_marked > 0) {
    parts.push(
      `e ${countText(closed.absentees_marked, "falta", "faltas")} de quem não tinha registro`,
    );
  }
  return parts.join(" ");
}

/** "15 pelo celular, 3 à mão, 2 faltas e 5 sem registro." */
function rollDetails(rows: AttendanceRowItem[]): string {
  const count = (test: (row: AttendanceRowItem) => boolean) =>
    rows.filter(test).length;
  const byPhone = count((r) => r.status === "presente" && r.method === "qr");
  const byHand = count((r) => r.status === "presente" && r.method === "manual");
  const absent = count((r) => r.status === "falta");
  const excused = count((r) => r.status === "justificada");
  const unmarked = count((r) => r.status === null);
  const parts = [
    byPhone > 0 && `${byPhone} pelo celular`,
    byHand > 0 && `${byHand} à mão`,
    absent > 0 && countText(absent, "falta", "faltas"),
    excused > 0 && countText(excused, "justificada", "justificadas"),
    unmarked > 0 && `${unmarked} sem registro`,
  ].filter((part) => typeof part === "string");
  return parts.length > 0 ? `${listText(parts)}.` : "";
}

/** "às 08:02" no dia da aula. Em outro dia, com a data. */
function whenText(iso: string, sessionDate: string): string {
  const [day, time] = dateTimeText(iso).split(" às ");
  return day === dateText(sessionDate) ? `às ${time}` : `em ${day} às ${time}`;
}

function howMarked(row: AttendanceRowItem, sessionDate: string): string {
  if (!row.status) return "Sem registro";
  const how = row.method === "qr" ? "Pelo celular" : "À mão";
  return row.marked_at ? `${how} ${whenText(row.marked_at, sessionDate)}` : how;
}

function RollRow({
  row,
  sessionDate,
  onMark,
}: {
  row: AttendanceRowItem;
  sessionDate: string;
  onMark: (status: AttendanceStatus) => void;
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2.5 py-3">
      <div className="min-w-0 basis-64 grow">
        <p className="font-medium text-text">{row.full_name}</p>
        <p className="text-[0.9375rem] text-secondary">
          {howMarked(row, sessionDate)}. Frequência de {numberText(row.frequency_pct)}%
          {row.dropout_alert && ", com duas faltas seguidas"}.
        </p>
        {row.refused_checkin_at && row.status && (
          <p className="aviso aviso-atencao mt-2">
            Leu o QR Code {whenText(row.refused_checkin_at, sessionDate)}, com a{" "}
            {row.status === "falta" ? "falta" : "justificativa"} já lançada. Se
            chegou depois, marque Presente.
          </p>
        )}
      </div>
      <div
        role="group"
        aria-label={`Situação de ${row.full_name}`}
        className="flex gap-1.5"
      >
        {CHOICES.map((choice) => {
          const chosen = row.status === choice;
          const { label, badgeClass } = ATTENDANCE_STATUS_META[choice];
          return (
            <button
              key={choice}
              type="button"
              aria-pressed={chosen}
              onClick={() => onMark(choice)}
              className={`min-h-11 rounded-tr-[0.95rem] border px-3 py-1.5 font-display text-[0.9375rem] font-medium transition-colors ${
                chosen
                  ? badgeClass
                  : "border-secondary/35 bg-surface text-secondary hover:border-secondary"
              }`}
            >
              {label}
            </button>
          );
        })}
      </div>
    </li>
  );
}
