"use client";

import { useState } from "react";
import { errorText } from "@/lib/api";

/**
 * Confirmar, recusar ou remover um celular. `onDone` lê a chamada de novo: confirmar pode dar
 * a presença, e um erro costuma ser a lista desatualizada.
 */
export function usePhoneAction(onDone: () => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setErrorMessage(null);
    try {
      await action();
    } catch (error) {
      setErrorMessage(errorText(error));
    }
    await onDone();
    setBusy(false);
  }

  return { run, busy, errorMessage };
}
