"use client";

import { useEffect, useState } from "react";
import { ApiError, openSessionQr, type QRFrame } from "@/lib/api";
import { frameAt } from "@/lib/qr-frames";
import { startStopwatch } from "@/lib/stopwatch";

const RENEW_AFTER_SECONDS = 30;
const RETRY_AFTER_SECONDS = 5;

/**
 * QR da sala, que troca de código sozinho. Os próximos códigos chegam juntos e são renovados
 * antes de acabar: uma queda de rede curta não aparece na tela.
 */
export function useRoomQr(sessionId: string) {
  const [image, setImage] = useState<string | null>(null);
  const [offline, setOffline] = useState(false);
  /** Por que a API parou de mandar códigos: chamada encerrada, QR fechado em outra tela. */
  const [stoppedBecause, setStoppedBecause] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let frames: QRFrame[] = [];
    let elapsed = startStopwatch();
    let askAt = 0;
    let asking = false;
    let opened = false;

    async function ask() {
      asking = true;
      try {
        const next = await openSessionQr(sessionId, opened);
        if (!active) return;
        opened = true;
        frames = next.frames;
        // Conta de quando chegaram: um código mostrado antes da hora seria recusado.
        elapsed = startStopwatch();
        askAt = RENEW_AFTER_SECONDS;
        setOffline(false);
      } catch (error) {
        if (!active) return;
        if (
          error instanceof ApiError &&
          error.status >= 400 &&
          error.status < 500
        ) {
          window.clearInterval(timer);
          setStoppedBecause(error.message);
          return;
        }
        askAt = elapsed() + RETRY_AFTER_SECONDS;
        setOffline(true);
      } finally {
        asking = false;
      }
    }

    function turn() {
      const seconds = elapsed();
      setImage(frameAt(frames, seconds)?.svg_data_uri ?? null);
      if (!asking && seconds >= askAt) ask();
    }

    const timer = window.setInterval(turn, 250);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [sessionId]);

  return { image, offline, stoppedBecause };
}
