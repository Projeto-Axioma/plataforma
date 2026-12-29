import { useId } from "react";
import MathField from "@/components/MathField";
import MathText from "@/components/MathText";
import type { StudentQuestion } from "@/lib/activities";
import { optionLetter, pointsText } from "@/lib/activity-text";

interface QuestionAnswerProps {
  question: StudentQuestion;
  number: number;
  value: string;
  /** Por que o site não aceitou a resposta. */
  problem: string | null;
  onChange: (value: string) => void;
  /** A pessoa saiu do campo de texto. */
  onLeave: () => void;
}

/** Questão com o campo para responder. */
export default function QuestionAnswer({
  question,
  number,
  value,
  problem,
  onChange,
  onLeave,
}: QuestionAnswerProps) {
  const id = useId();
  return (
    <fieldset
      aria-describedby={`${id}-enunciado`}
      className="cartao min-w-0 p-5 sm:p-6"
    >
      <legend className="float-left font-display text-lg font-semibold text-text">
        Questão {number}
        <span className="ml-3 font-sans text-[0.9375rem] font-normal text-secondary">
          {pointsText(question.points)}
        </span>
      </legend>
      <p
        id={`${id}-enunciado`}
        className="clear-both max-w-3xl whitespace-pre-line pt-2 text-base leading-relaxed text-text [overflow-wrap:anywhere]"
      >
        <MathText>{question.statement}</MathText>
      </p>

      <div className="mt-4 max-w-3xl">
        {question.kind === "multipla_escolha" && (
          <div className="space-y-2">
            {question.options.map((option, index) => {
              const letter = optionLetter(index);
              return (
                <label
                  key={letter}
                  className="cartao-item flex cursor-pointer items-baseline gap-3 px-4 py-3 text-base hover:border-secondary has-checked:border-secondary has-checked:bg-alternative/40"
                >
                  <input
                    type="radio"
                    name={id}
                    value={letter}
                    checked={value === letter}
                    onChange={() => onChange(letter)}
                    className="size-4 shrink-0 translate-y-0.5 accent-secondary"
                  />
                  <span className="font-medium">{letter})</span>
                  <span className="min-w-0 [overflow-wrap:anywhere]">
                    <MathText>{option}</MathText>
                  </span>
                </label>
              );
            })}
          </div>
        )}

        {question.kind === "numerica" && (
          <label className="block max-w-xs">
            <span className="rotulo-campo mb-1.5">Sua resposta</span>
            <input
              type="text"
              autoComplete="off"
              maxLength={40}
              value={value}
              onChange={(event) => onChange(event.target.value)}
              onBlur={onLeave}
              aria-invalid={problem !== null}
              aria-describedby={problem ? `${id}-problema` : `${id}-formato`}
              className="campo-compacto"
            />
            <span id={`${id}-formato`} className="mt-1 block text-sm text-text">
              Só o número, como 3,5 ou 7/3.
            </span>
          </label>
        )}

        {question.kind === "aberta" && (
          <MathField
            label="Sua resposta"
            rows={6}
            maxLength={5000}
            value={value}
            onChange={onChange}
            onBlur={onLeave}
          />
        )}

        {problem && (
          <p
            id={`${id}-problema`}
            role="alert"
            className="aviso aviso-erro mt-3"
          >
            {problem}
          </p>
        )}
      </div>
    </fieldset>
  );
}
