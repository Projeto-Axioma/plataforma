"use client";

import { useState } from "react";
import PhoneOnly from "@/components/attendance/PhoneOnly";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  getMyPhones,
  phoneErrorText,
  registerThisPhone,
  type MyPhones,
} from "@/lib/checkin";
import { phoneIsRemembered, rememberPhone } from "@/lib/checkin-memory";
import { dateTimeText } from "@/lib/date-time";
import { useLoaded } from "@/lib/use-loaded";

/** O celular com que o aluno marca presença: cadastrar, acompanhar e trocar. */
export default function MyPhone() {
  const { data: phones, setData, errorMessage, reload } =
    useLoaded(getMyPhones);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const hasPhone = Boolean(phones?.confirmed ?? phones?.waiting);

  async function handleRegister() {
    setBusy(true);
    setProblem(null);
    try {
      setData(await registerThisPhone());
      rememberPhone();
    } catch (error) {
      setProblem(phoneErrorText(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="titulo-celular" className="cartao p-5 sm:p-6">
      <h2
        id="titulo-celular"
        className="font-display text-2xl font-semibold text-text"
      >
        Seu celular
      </h2>
      {!phones ? (
        <div className="mt-3">
          <ParteCarregando erro={errorMessage} aoTentar={reload} />
        </div>
      ) : (
        <div className="mt-3 max-w-3xl space-y-4 text-base leading-relaxed text-text">
          <PhoneStatus phones={phones} />
          {problem && (
            <p role="alert" className="aviso aviso-erro">
              {problem}
            </p>
          )}
          {hasPhone && phoneIsRemembered() ? (
            <p>
              Trocou de aparelho? Abra esta página no celular novo e cadastre-o
              por lá.
            </p>
          ) : (
            <PhoneOnly>
              <button
                type="button"
                disabled={busy}
                onClick={handleRegister}
                className={`botao botao-pequeno ${hasPhone ? "botao-contorno" : "botao-principal"}`}
              >
                {hasPhone ? "Trocar por este celular" : "Cadastrar este celular"}
              </button>
            </PhoneOnly>
          )}
        </div>
      )}
    </section>
  );
}

function PhoneStatus({ phones: { confirmed, waiting } }: { phones: MyPhones }) {
  if (!confirmed && !waiting) {
    return (
      <p>
        Cadastre o celular que você leva para a aula. Depois, todo sábado, você
        aponta a câmera para o QR Code da sala e confirma a presença com a
        digital, o rosto ou a senha da tela. Nada disso chega ao site.
      </p>
    );
  }
  return (
    <>
      {confirmed && (
        <p>
          Você marca presença com o seu {confirmed.label}, cadastrado em{" "}
          {dateTimeText(confirmed.registered_at)}.
        </p>
      )}
      {waiting && (
        <p>
          Falta a equipe confirmar o {waiting.label} que você cadastrou em{" "}
          {dateTimeText(waiting.registered_at)}. Na próxima aula, leia o QR Code
          da sala com ele e mostre a tela a alguém da equipe.
          {confirmed && " Até lá, o outro continua valendo."}
        </p>
      )}
    </>
  );
}
