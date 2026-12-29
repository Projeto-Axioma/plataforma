import { LOGIN_EXPIRED, type PendingAnswers } from "@/lib/answer-saver";

interface UnsavedAnswersAlertProps {
  pending: PendingAnswers;
  className?: string;
}

/** Aviso de que nada está sendo salvo agora: falta conexão, ou o login venceu. */
export default function UnsavedAnswersAlert({
  pending,
  className = "",
}: UnsavedAnswersAlertProps) {
  // Vale para todas as respostas da fila: aparece uma vez só.
  const problem = [...pending.values()].find(
    (answer) => answer.problem && !answer.refused,
  )?.problem;
  if (!problem) return null;
  return (
    <p role="alert" className={`aviso aviso-erro ${className}`}>
      {problem}{" "}
      {problem === LOGIN_EXPIRED && (
        <a href="/entrar" target="_blank" className="link-texto">
          Abrir o login em outra aba
        </a>
      )}
    </p>
  );
}
