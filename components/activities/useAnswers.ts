"use client";

import { useState } from "react";
import { saveActivityAnswer, type StudentQuestion } from "@/lib/activities";
import { isNumberText } from "@/lib/activity-text";
import { useAnswerSaver } from "@/lib/use-answer-saver";

/** Enquanto a pessoa escreve, salva no máximo a cada três segundos. */
const TYPING_DELAY_MS = 3000;

/** Respostas de uma tentativa em andamento, salvas conforme o aluno responde. */
export function useAnswers(
  activityId: string,
  questions: StudentQuestion[],
  onClosed: (message: string) => void,
) {
  const [values, setValues] = useState<ReadonlyMap<string, string>>(
    () => new Map(questions.map(({ id, value }) => [id, value ?? ""])),
  );
  const { pending, saver } = useAnswerSaver({
    send: (questionId, value) =>
      saveActivityAnswer(activityId, questionId, value),
    onClosed,
  });

  function change({ id, kind }: StudentQuestion, value: string) {
    setValues((current) => new Map(current).set(id, value));
    if (kind === "multipla_escolha") saver.set(id, value);
    // Um número pela metade ("3,") só é enviado, e recusado, quando a pessoa sai do campo.
    else if (kind === "aberta" || value === "" || isNumberText(value)) {
      saver.set(id, value, TYPING_DELAY_MS);
    }
  }

  function leaveField({ id, kind }: StudentQuestion) {
    const value = values.get(id) ?? "";
    if (kind === "numerica" && value !== "" && !isNumberText(value)) {
      saver.set(id, value);
    } else {
      saver.flush();
    }
  }

  return { values, pending, change, leaveField, flush: saver.flush };
}
