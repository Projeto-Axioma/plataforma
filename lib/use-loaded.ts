"use client";

import { useCallback, useEffect, useState } from "react";
import { errorText } from "@/lib/api";

/**
 * Dado que a tela lê da API ao abrir. `load` precisa vir de um `useCallback`.
 *
 * `reload` lê de novo sem apagar o que está à vista.
 */
export function useLoaded<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const reload = useCallback(
    () =>
      load().then(
        (loaded) => {
          setData(loaded);
          setErrorMessage(null);
        },
        (error) => setErrorMessage(errorText(error)),
      ),
    [load],
  );

  useEffect(() => {
    reload();
  }, [reload]);

  return { data, setData, errorMessage, setErrorMessage, reload };
}
