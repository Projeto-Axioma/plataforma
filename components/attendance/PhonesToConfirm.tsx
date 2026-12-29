"use client";

import { usePhoneAction } from "@/components/attendance/use-phone-action";
import {
  confirmPhone,
  removePhone,
  type AttendanceRowItem,
  type WaitingPhone,
} from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";

export type RowWithWaitingPhone = AttendanceRowItem & {
  waiting_phone: WaitingPhone;
};

/** Celulares que os alunos cadastraram e que a equipe ainda não confirmou. */
export default function PhonesToConfirm({
  rows,
  onDone,
}: {
  rows: RowWithWaitingPhone[];
  onDone: () => Promise<void>;
}) {
  const { run, busy, errorMessage } = usePhoneAction(onDone);
  // Quem leu o QR desta aula está na sala, com o celular na mão: vem primeiro.
  const scannedFirst = [...rows].sort(
    (a, b) =>
      Number(b.waiting_phone.scanned_here) -
      Number(a.waiting_phone.scanned_here),
  );

  return (
    <section
      aria-labelledby="titulo-confirmar"
      className="painel border-l-4 border-l-dados p-5 sm:p-6"
    >
      <h2
        id="titulo-confirmar"
        className="font-display text-xl font-semibold text-text"
      >
        Celulares para confirmar ({rows.length})
      </h2>
      <p className="mt-2 max-w-3xl text-base leading-relaxed text-text">
        Chame o aluno pelo nome e confira se é o mesmo que aparece na tela do
        celular dele. Quem leu o QR Code desta aula ganha a presença na hora.
      </p>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-3">
          {errorMessage}
        </p>
      )}
      <ul className="mt-3 divide-y divide-secondary/15">
        {scannedFirst.map(({ full_name, phone, waiting_phone }) => (
          <li
            key={waiting_phone.id}
            className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-3"
          >
            <div className="min-w-0 basis-64 grow">
              <p className="font-medium text-text">{full_name}</p>
              <p className="text-[0.9375rem] text-secondary">
                {waiting_phone.label}
                {waiting_phone.scanned_here
                  ? ", leu o QR Code desta aula."
                  : `, cadastrado em ${dateTimeText(waiting_phone.registered_at)}. Ainda não leu o QR Code.`}
                {phone && ` Vai no lugar do ${phone.label} de antes.`}
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => run(() => confirmPhone(waiting_phone.id))}
                className="botao-mini botao-principal min-h-11"
              >
                Confirmar
                <span className="sr-only"> o celular de {full_name}</span>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => run(() => removePhone(waiting_phone.id))}
                className="botao-mini botao-contorno min-h-11"
              >
                Recusar
                <span className="sr-only"> o celular de {full_name}</span>
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
