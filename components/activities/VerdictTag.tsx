const TONES = {
  right: "border-computacao/40 bg-computacao/15 text-secondary",
  wrong: "border-fisica/35 bg-fisica/10 text-fisica",
  neutral: "border-secondary/25 text-secondary",
};

/** Etiqueta da correção de uma questão: certa, errada ou nenhuma das duas. */
export default function VerdictTag({
  tone,
  children,
}: {
  tone: keyof typeof TONES;
  children: string;
}) {
  return <span className={`etiqueta ${TONES[tone]}`}>{children}</span>;
}

/** A mesma etiqueta, a partir do que a API diz da resposta (nulo: não é certa nem errada). */
export function AnswerVerdict({ correct }: { correct: boolean | null }) {
  if (correct === null) return null;
  return correct ? (
    <VerdictTag tone="right">Certa</VerdictTag>
  ) : (
    <VerdictTag tone="wrong">Errada</VerdictTag>
  );
}
