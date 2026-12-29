import VerdictTag, { AnswerVerdict } from "@/components/activities/VerdictTag";
import MathText from "@/components/MathText";
import type { StudentQuestion } from "@/lib/activities";
import { optionLetter, pointsText } from "@/lib/activity-text";
import { numberText } from "@/lib/text";

function Verdict({ question }: { question: StudentQuestion }) {
  const { is_annulled, value, kind, feedback } = question;
  if (is_annulled) {
    return (
      <VerdictTag tone="neutral">Anulada: todos ganham os pontos</VerdictTag>
    );
  }
  if (value === null)
    return <VerdictTag tone="neutral">Sem resposta</VerdictTag>;
  if (!feedback) return null;
  if (kind === "aberta" && feedback.points === null) {
    return <VerdictTag tone="neutral">Espera correção</VerdictTag>;
  }
  return <AnswerVerdict correct={feedback.correct} />;
}

/** Questão já entregue, com a resposta do aluno e a correção que ele pode ver. */
export default function CorrectedQuestion({
  question,
  number,
}: {
  question: StudentQuestion;
  number: number;
}) {
  const { feedback, value } = question;
  const rightAnswer = feedback?.correct_answer ?? null;

  return (
    <article className="cartao p-5 sm:p-6">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <h2 className="font-display text-lg font-semibold text-text">
          Questão {number}
        </h2>
        <p className="text-[0.9375rem] text-secondary">
          {feedback && feedback.points !== null
            ? `${numberText(feedback.points)} de ${pointsText(question.points)}`
            : pointsText(question.points)}
        </p>
        <Verdict question={question} />
      </header>
      <p className="mt-2 max-w-3xl whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
        <MathText>{question.statement}</MathText>
      </p>

      {question.kind === "multipla_escolha" ? (
        <ol className="mt-3 max-w-3xl space-y-1.5">
          {question.options.map((option, index) => {
            const letter = optionLetter(index);
            return (
              <li
                key={letter}
                className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-base text-text"
              >
                <span className="font-medium">{letter})</span>
                <span className="min-w-0 [overflow-wrap:anywhere]">
                  <MathText>{option}</MathText>
                </span>
                {letter === value && (
                  <VerdictTag tone="neutral">Sua resposta</VerdictTag>
                )}
                {letter === rightAnswer && (
                  <VerdictTag tone="right">Resposta certa</VerdictTag>
                )}
              </li>
            );
          })}
        </ol>
      ) : (
        <>
          {value !== null && <Block label="Sua resposta" text={value} />}
          {rightAnswer !== null && (
            <Block label="Resposta certa" text={rightAnswer} />
          )}
        </>
      )}
      {feedback?.comment && (
        <Block label="Comentário da equipe" text={feedback.comment} />
      )}
      {feedback?.explanation && (
        <Block label="Resolução" text={feedback.explanation} />
      )}
    </article>
  );
}

function Block({ label, text }: { label: string; text: string }) {
  return (
    <div className="mt-4 max-w-3xl border-l-2 border-secondary/30 pl-4">
      <h3 className="text-sm font-medium text-secondary">{label}</h3>
      <p className="mt-1 whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
        <MathText>{text}</MathText>
      </p>
    </div>
  );
}
