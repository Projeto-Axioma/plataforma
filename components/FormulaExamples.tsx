import MathText from "@/components/MathText";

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

/** Exemplos de fórmula, para tocar e pôr no texto. */
export default function FormulaExamples({
  onPick,
}: {
  onPick: (tex: string) => void;
}) {
  return (
    <ul className="mt-2 flex flex-wrap gap-2">
      {EXAMPLES.map(({ name, tex }) => (
        <li key={tex}>
          <button
            type="button"
            onClick={() => onPick(tex)}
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
  );
}
