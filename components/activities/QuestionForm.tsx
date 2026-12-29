"use client";

import { useState, type FormEvent } from "react";
import MathField from "@/components/MathField";
import MathText from "@/components/MathText";
import type {
  QuestionInput,
  QuestionKind,
  StaffQuestion,
} from "@/lib/activities";
import { optionLetter } from "@/lib/activity-text";
import { errorText } from "@/lib/api";
import { hasMath } from "@/lib/math-text";

/** Limites da API (api/app/schemas/activity.py). */
const MIN_OPTIONS = 2;
const MAX_OPTIONS = 6;

const KIND_CHOICES: Record<QuestionKind, string> = {
  multipla_escolha: "Múltipla escolha, que o site corrige",
  numerica: "Resposta numérica, que o site corrige",
  aberta: "Questão aberta, que você corrige",
};

interface QuestionFormProps {
  /** Questão que está sendo mudada; sem ela, é uma nova. */
  question?: StaffQuestion;
  defaultKind?: QuestionKind;
  number: number;
  /** A turma já começou a responder: as alternativas não entram nem saem. */
  locked: boolean;
  autoFocus?: boolean;
  /** `another`: a pessoa quer escrever mais uma em seguida. */
  onSave: (input: QuestionInput, another: boolean) => Promise<void>;
  onCancel?: () => void;
}

export default function QuestionForm({
  question,
  defaultKind = "multipla_escolha",
  number,
  locked,
  autoFocus,
  onSave,
  onCancel,
}: QuestionFormProps) {
  const [kind, setKind] = useState(question?.kind ?? defaultKind);
  const [statement, setStatement] = useState(question?.statement ?? "");
  const [options, setOptions] = useState(
    question?.options.length ? question.options : ["", "", "", ""],
  );
  // Posição da alternativa certa, que muda de letra se uma anterior sair.
  const [rightOption, setRightOption] = useState<number | null>(() => {
    const index = question?.options.findIndex(
      (_, position) => optionLetter(position) === question.correct_answer,
    );
    return index === undefined || index < 0 ? null : index;
  });
  const [answer, setAnswer] = useState(
    question?.kind === "numerica" ? (question.correct_answer ?? "") : "",
  );
  const [tolerance, setTolerance] = useState(String(question?.tolerance ?? 0));
  const [explanation, setExplanation] = useState(question?.explanation ?? "");
  const [points, setPoints] = useState(String(question?.points ?? 1));
  const [isAnnulled, setIsAnnulled] = useState(question?.is_annulled ?? false);
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  function removeOption(index: number) {
    setOptions(options.filter((_, position) => position !== index));
    if (rightOption === index) setRightOption(null);
    else if (rightOption !== null && rightOption > index) {
      setRightOption(rightOption - 1);
    }
  }

  function buildInput(): QuestionInput {
    // Alternativa em branco não conta, e a letra da certa sai das que ficaram.
    const filled = options
      .map((text, index) => ({
        text: text.trim(),
        isRight: index === rightOption,
      }))
      .filter(({ text }) => text !== "");
    const rightIndex = filled.findIndex(({ isRight }) => isRight);
    const answers: Record<QuestionKind, string | null> = {
      multipla_escolha: rightIndex >= 0 ? optionLetter(rightIndex) : null,
      numerica: answer,
      aberta: null,
    };
    return {
      kind,
      statement,
      options:
        kind === "multipla_escolha" ? filled.map(({ text }) => text) : [],
      correct_answer: answers[kind],
      tolerance: kind === "numerica" ? Number(tolerance) : 0,
      explanation,
      points: Number(points),
      is_annulled: isAnnulled,
    };
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const { submitter } = event.nativeEvent as SubmitEvent;
    setBusy(true);
    setErrorMessage(null);
    try {
      await onSave(buildInput(), submitter?.id === "salvar-e-escrever-outra");
    } catch (error) {
      setErrorMessage(errorText(error));
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      aria-label={`Questão ${number}`}
      className="cartao space-y-5 p-5 sm:p-6"
    >
      <h2 className="font-display text-xl font-semibold text-text">
        Questão {number}
      </h2>
      <div className="grid max-w-3xl gap-4 sm:grid-cols-[3fr_1fr]">
        <label>
          <span className="rotulo-campo mb-1.5">Tipo</span>
          <select
            value={kind}
            disabled={locked}
            onChange={(event) => setKind(event.target.value as QuestionKind)}
            className="campo-compacto"
          >
            {Object.entries(KIND_CHOICES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="rotulo-campo mb-1.5">Pontos</span>
          <input
            type="number"
            required
            min={0.01}
            max={100}
            step="any"
            value={points}
            onChange={(event) => setPoints(event.target.value)}
            className="campo-compacto"
          />
        </label>
      </div>

      <div className="max-w-3xl">
        <MathField
          label="Enunciado"
          value={statement}
          onChange={setStatement}
          required
          maxLength={4000}
          autoFocus={autoFocus}
        />
      </div>

      {kind === "multipla_escolha" && (
        <fieldset className="max-w-3xl">
          <legend className="rotulo-campo">
            Alternativas: marque a certa. As que ficarem em branco não entram.
          </legend>
          <ul className="mt-2 space-y-2.5">
            {options.map((option, index) => {
              const letter = optionLetter(index);
              return (
                <li key={index}>
                  <div className="flex items-center gap-3">
                    <input
                      type="radio"
                      name={`certa-${number}`}
                      checked={rightOption === index}
                      onChange={() => setRightOption(index)}
                      aria-label={`A alternativa ${letter} é a certa`}
                      className="size-5 shrink-0 accent-secondary"
                    />
                    <span aria-hidden="true" className="w-5 font-medium">
                      {letter})
                    </span>
                    <input
                      type="text"
                      aria-label={`Alternativa ${letter}`}
                      maxLength={500}
                      value={option}
                      onChange={(event) =>
                        setOptions(
                          options.map((text, position) =>
                            position === index ? event.target.value : text,
                          ),
                        )
                      }
                      className="campo-compacto"
                    />
                    {!locked && options.length > MIN_OPTIONS && (
                      <button
                        type="button"
                        onClick={() => removeOption(index)}
                        className="link-texto shrink-0 text-[0.9375rem]"
                      >
                        Tirar
                        <span className="sr-only"> a alternativa {letter}</span>
                      </button>
                    )}
                  </div>
                  {hasMath(option) && (
                    <p className="mt-1.5 pl-16 text-base text-text">
                      <MathText>{option}</MathText>
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
          {!locked && options.length < MAX_OPTIONS && (
            <button
              type="button"
              onClick={() => setOptions([...options, ""])}
              className="botao-mini botao-contorno mt-3"
            >
              Acrescentar alternativa
            </button>
          )}
        </fieldset>
      )}

      {kind === "numerica" && (
        <div className="grid max-w-3xl gap-4 sm:grid-cols-2">
          <label>
            <span className="rotulo-campo mb-1.5">Resposta certa</span>
            <input
              type="text"
              required
              maxLength={40}
              value={answer}
              onChange={(event) => setAnswer(event.target.value)}
              className="campo-compacto"
            />
            <span className="mt-1 block text-sm text-text">
              Um número, como 3,5 ou 7/3. O aluno pode responder dos dois
              jeitos.
            </span>
          </label>
          <label>
            <span className="rotulo-campo mb-1.5">Diferença aceita</span>
            <input
              type="number"
              required
              min={0}
              step="any"
              value={tolerance}
              onChange={(event) => setTolerance(event.target.value)}
              className="campo-compacto"
            />
            <span className="mt-1 block text-sm text-text">
              Com 0,01, quem arredondou para duas casas também acerta.
            </span>
          </label>
        </div>
      )}

      <div className="max-w-3xl">
        <MathField
          label="Resolução (opcional)"
          hint="O aluno lê junto com a correção, quando não pode mais tentar."
          value={explanation}
          onChange={setExplanation}
          rows={3}
          maxLength={4000}
        />
      </div>

      {question && (
        <label className="flex items-start gap-3 text-base">
          <input
            type="checkbox"
            checked={isAnnulled}
            onChange={(event) => setIsAnnulled(event.target.checked)}
            className="mt-1 size-4 shrink-0 accent-secondary"
          />
          Anular a questão: todos ganham os pontos dela
        </label>
      )}

      {errorMessage && (
        <p role="alert" className="aviso aviso-erro">
          {errorMessage}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={busy}
          className="botao botao-pequeno botao-principal"
        >
          {busy ? "Salvando..." : "Salvar questão"}
        </button>
        {!question && (
          <button
            type="submit"
            id="salvar-e-escrever-outra"
            disabled={busy}
            className="botao botao-pequeno botao-contorno"
          >
            Salvar e escrever outra
          </button>
        )}
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="link-texto px-2 text-base"
          >
            Cancelar
          </button>
        )}
      </div>
    </form>
  );
}
