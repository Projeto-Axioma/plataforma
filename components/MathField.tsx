"use client";

import { useId, useRef, useState } from "react";
import FormulaExamples from "@/components/FormulaExamples";
import MathText from "@/components/MathText";
import { hasMath } from "@/lib/math-text";

interface MathFieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  hint?: string;
  rows?: number;
  required?: boolean;
  minLength?: number;
  maxLength: number;
  autoFocus?: boolean;
}

/** Campo de texto que aceita fórmulas, com exemplos para inserir e a prévia do resultado. */
export default function MathField({
  label,
  value,
  onChange,
  onBlur,
  hint,
  rows = 4,
  required,
  minLength,
  maxLength,
  autoFocus,
}: MathFieldProps) {
  const id = useId();
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const [helpOpen, setHelpOpen] = useState(false);

  function insert(tex: string) {
    const field = fieldRef.current;
    if (!field) return;
    field.focus();
    field.setRangeText(
      `$${tex}$`,
      field.selectionStart,
      field.selectionEnd,
      "end",
    );
    onChange(field.value);
  }

  return (
    <div>
      <label htmlFor={id} className="rotulo-campo">
        {label}
      </label>
      {hint && (
        <p id={`${id}-dica`} className="mt-1 text-sm text-text">
          {hint}
        </p>
      )}
      <textarea
        ref={fieldRef}
        id={id}
        rows={rows}
        required={required}
        minLength={minLength}
        maxLength={maxLength}
        autoFocus={autoFocus}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
        aria-describedby={hint ? `${id}-dica` : undefined}
        className="campo-compacto mt-1.5 block resize-y"
      />

      <details
        className="mt-2 text-sm"
        onToggle={(event) => setHelpOpen(event.currentTarget.open)}
      >
        <summary className="link-texto w-fit cursor-pointer py-1">
          Escrever uma fórmula
        </summary>
        <p className="mt-2 text-text">
          A fórmula vai entre dois cifrões. Toque em um exemplo para colocá-lo
          no texto e troque os números e as letras.
        </p>
        {helpOpen && <FormulaExamples onPick={insert} />}
      </details>

      {hasMath(value) && (
        <div className="mt-3 border-l-2 border-secondary/30 pl-4">
          <p className="text-sm font-medium text-secondary">
            Como vai aparecer
          </p>
          <p className="mt-1 whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
            <MathText>{value}</MathText>
          </p>
        </div>
      )}
    </div>
  );
}
