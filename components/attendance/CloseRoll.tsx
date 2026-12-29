"use client";

import { useState, type FormEvent } from "react";
import {
  ApiError,
  closeClassSession,
  errorText,
  type SessionCloseResponse,
} from "@/lib/api";
import { countText } from "@/lib/text";

/**
 * Encerrar a chamada, com a contagem da sala: ela mostra a presença marcada de fora, que o
 * celular não tem como perceber.
 */
export default function CloseRoll({
  sessionId,
  unmarked,
  waitingPhones,
  onClosed,
  onCancel,
}: {
  sessionId: string;
  /** Alunos sem registro, que ficam com falta. */
  unmarked: number;
  /** Alunos que leram o QR desta aula com um celular que ninguém confirmou ainda. */
  waitingPhones: number;
  onClosed: (closed: SessionCloseResponse) => void;
  onCancel: () => void;
}) {
  const [headCount, setHeadCount] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [differs, setDiffers] = useState(false);

  async function close(despiteDifference: boolean) {
    setBusy(true);
    setErrorMessage(null);
    try {
      onClosed(
        await closeClassSession(
          sessionId,
          headCount === "" ? null : Number(headCount),
          despiteDifference,
        ),
      );
    } catch (error) {
      setErrorMessage(errorText(error));
      setDiffers(error instanceof ApiError && error.status === 409);
      setBusy(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    close(false);
  }

  return (
    <form
      onSubmit={handleSubmit}
      aria-labelledby="titulo-encerrar"
      className="painel mt-5 p-5 sm:p-6"
    >
      <h3
        id="titulo-encerrar"
        className="font-display text-xl font-semibold text-text"
      >
        Encerrar a chamada
      </h3>
      {waitingPhones > 0 && (
        <p className="aviso aviso-atencao mt-4">
          {countText(
            waitingPhones,
            "aluno leu o QR Code e espera",
            "alunos leram o QR Code e esperam",
          )}{" "}
          a confirmação do celular. Confirme antes de encerrar, ou{" "}
          {waitingPhones === 1 ? "ele fica" : "eles ficam"} com falta.
        </p>
      )}
      <label htmlFor="alunos-na-sala" className="mt-4 block text-base font-medium text-text">
        Quantos alunos estão na sala?
      </label>
      <p id="dica-contagem" className="mt-1 max-w-2xl text-base text-text">
        Conte as pessoas, sem olhar o total da lista. Se o número não bater,
        confira pelo nome: alguém pode ter marcado de fora. Quem não contou
        deixa em branco.
      </p>
      <input
        id="alunos-na-sala"
        type="number"
        inputMode="numeric"
        min={0}
        max={999}
        autoFocus
        aria-describedby="dica-contagem"
        value={headCount}
        onChange={(event) => {
          setHeadCount(event.target.value);
          setErrorMessage(null);
          setDiffers(false);
        }}
        className="campo mt-3 w-32"
      />
      {unmarked > 0 && (
        <p className="mt-3 text-base text-text">
          {countText(unmarked, "aluno", "alunos")} sem registro{" "}
          {unmarked === 1 ? "vai" : "vão"} ficar com falta.
        </p>
      )}
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMessage}
        </p>
      )}
      <div className="mt-5 flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={busy}
          className="botao botao-pequeno botao-principal"
        >
          Encerrar
        </button>
        {differs && (
          <button
            type="button"
            disabled={busy}
            onClick={() => close(true)}
            className="botao botao-pequeno botao-contorno"
          >
            Encerrar assim mesmo
          </button>
        )}
        <button
          type="button"
          disabled={busy}
          onClick={onCancel}
          className="link-texto px-2 text-base"
        >
          Voltar à lista
        </button>
      </div>
    </form>
  );
}
