"use client";

import { useEffect, useRef } from "react";
import { useRoomQr } from "@/components/attendance/use-room-qr";
import { closeSessionQr } from "@/lib/api";
import { countText } from "@/lib/text";

/**
 * QR da sala, em tela cheia para projetar. Fica só ele: a frequência de cada aluno, que está
 * na lista da chamada, não vai para a projeção.
 */
export default function RoomQr({
  sessionId,
  courseName,
  topic,
  present,
  total,
  waitingPhones,
  onClose,
}: {
  sessionId: string;
  courseName: string;
  topic: string;
  present: number;
  total: number;
  /** Celulares novos, à espera da confirmação da equipe. */
  waitingPhones: number;
  onClose: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const { image, offline, stoppedBecause } = useRoomQr(sessionId);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  function handleClose() {
    // Se o pedido se perder, o código deixa de valer sozinho em menos de dois minutos.
    if (!stoppedBecause) closeSessionQr(sessionId).catch(() => undefined);
    onClose();
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="titulo-qr-da-sala"
      onClose={handleClose}
      className="fixed inset-0 m-0 h-dvh max-h-none w-screen max-w-none overflow-auto bg-surface p-0 text-text"
    >
      <div className="flex min-h-full flex-col items-center justify-center gap-[4vmin] p-[4vmin] landscape:flex-row landscape:gap-[6vmin]">
        <div className="flex aspect-square w-[min(88vw,60dvh)] shrink-0 items-center justify-center landscape:w-[min(52vw,88dvh)]">
          {image && !stoppedBecause ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={image}
              alt="QR Code da chamada"
              className="h-full w-full"
            />
          ) : (
            <p
              role={stoppedBecause || offline ? "alert" : "status"}
              className="max-w-md text-center text-xl leading-relaxed"
            >
              {stoppedBecause ??
                (offline
                  ? "Sem resposta do site. Confira a internet: a tela tenta de novo sozinha."
                  : "Preparando o QR Code...")}
            </p>
          )}
        </div>
        <div className="max-w-xl">
          <h2
            id="titulo-qr-da-sala"
            className="font-display text-[clamp(1.75rem,4.5vmin,4rem)] font-semibold leading-tight tracking-tight"
          >
            {courseName}
          </h2>
          <p className="mt-1 text-[clamp(1rem,2.2vmin,1.75rem)] text-secondary">
            {topic}
          </p>
          <p className="mt-[3vmin] text-[clamp(1.125rem,2.8vmin,2.25rem)] leading-snug">
            Aponte a câmera do celular para o código e confirme sua presença.
          </p>
          <p
            role="status"
            className="mt-[3vmin] font-display text-[clamp(1.5rem,4vmin,3.5rem)] font-semibold leading-tight text-secondary"
          >
            {present} de {total} presentes
          </p>
          {waitingPhones > 0 && (
            <p className="mt-2 text-[clamp(1rem,2.2vmin,1.75rem)] text-secondary">
              {countText(waitingPhones, "celular espera", "celulares esperam")}{" "}
              a confirmação da equipe.
            </p>
          )}
          {offline && image && (
            <p className="aviso aviso-atencao mt-4 text-base">
              Sem internet agora. O código ainda vale por alguns segundos.
            </p>
          )}
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            className="botao botao-contorno mt-[4vmin]"
          >
            {stoppedBecause ? "Voltar à chamada" : "Fechar o QR Code"}
          </button>
        </div>
      </div>
    </dialog>
  );
}
