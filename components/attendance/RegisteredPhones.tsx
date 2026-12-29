"use client";

import { usePhoneAction } from "@/components/attendance/use-phone-action";
import { removePhone, type AttendanceRowItem } from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";

/** Celulares que já marcam presença, para descadastrar o de quem o perdeu. */
export default function RegisteredPhones({
  rows,
  onDone,
}: {
  rows: AttendanceRowItem[];
  onDone: () => Promise<void>;
}) {
  const { run, busy, errorMessage } = usePhoneAction(onDone);
  const withPhone = rows.flatMap(({ full_name, phone }) =>
    phone ? [{ full_name, phone }] : [],
  );
  if (withPhone.length === 0) return null;

  function handleRemove(fullName: string, phoneId: string) {
    if (
      window.confirm(
        `Remover o celular de ${fullName}? Para marcar presença por ele, será preciso cadastrar de novo.`,
      )
    ) {
      run(() => removePhone(phoneId));
    }
  }

  return (
    <details className="cartao p-5 sm:p-6">
      <summary className="cursor-pointer font-display text-lg font-medium text-secondary">
        Celulares cadastrados ({withPhone.length} de {rows.length} alunos)
      </summary>
      <p className="mt-3 max-w-3xl text-base leading-relaxed text-text">
        Quem trocou de aparelho cadastra o novo por ele mesmo, e o pedido
        aparece nesta página para confirmar. Remova o celular de quem o perdeu.
      </p>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-3">
          {errorMessage}
        </p>
      )}
      <ul className="mt-3 divide-y divide-secondary/15">
        {withPhone.map(({ full_name, phone }) => (
          <li
            key={phone.id}
            className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-2.5"
          >
            <p className="min-w-0 basis-64 grow text-base text-text">
              {full_name}
              <span className="text-secondary">
                , {phone.label}, desde {dateTimeText(phone.registered_at)}
              </span>
            </p>
            <button
              type="button"
              disabled={busy}
              onClick={() => handleRemove(full_name, phone.id)}
              className="botao-mini botao-contorno"
            >
              Remover
              <span className="sr-only"> o celular de {full_name}</span>
            </button>
          </li>
        ))}
      </ul>
    </details>
  );
}
