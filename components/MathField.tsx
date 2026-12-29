"use client";

import { useId, useRef, useState } from "react";
import MathText from "@/components/MathText";
import { hasMath } from "@/lib/math-text";

/** O que um aluno do ensino médio mais escreve, do mais simples ao de cálculo. */
const EXAMPLES: Array<{ name: string; tex: string }> = [
  { name: "Potência", tex: "x^2" },
  { name: "Índice", tex: "a_1" },
  { name: "Fração", tex: "\\frac{a}{b}" },
  { name: "Raiz", tex: "\\sqrt{x}" },
  { name: "Vezes", tex: "3 \\cdot 4" },
  { name: "Menor ou igual", tex: "x \\le 5" },
  { name: "Diferente", tex: "a \\ne b" },
  { name: "Pi", tex: "\\pi" },
  { name: "Somatório", tex: "\\sum_{k=1}^{n} k" },
  { name: "Limite", tex: "\\lim_{x \\to 0} f(x)" },
  { name: "Integral", tex: "\\int_0^1 x \\, dx" },
];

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
        {helpOpen && (
          <ul className="mt-2 flex flex-wrap gap-2">
            {EXAMPLES.map(({ name, tex }) => (
              <li key={tex}>
                <button
                  type="button"
                  onClick={() => insert(tex)}
                  className="cartao-item flex h-full items-center gap-3 px-3 py-1.5 text-left hover:border-secondary"
                >
                  <span aria-hidden="true" className="text-base">
                    <MathText>{`$${tex}$`}</MathText>
                  </span>
                  <span>
                    <span className="block font-medium text-secondary">
                      {name}
                    </span>
                    <code className="block font-mono text-text">{`$${tex}$`}</code>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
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
