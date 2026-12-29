export interface MathPart {
  text: string;
  /** Fórmula na linha do texto, em destaque numa linha só dela, ou texto comum. */
  math: "inline" | "block" | null;
}

/*
 * Fórmula entre $$ e $$, ou entre $ e $. Como no Pandoc, o $ que abre fica colado na
 * fórmula, e o que fecha não pode ter um número logo depois. Assim, "R$ 5 e R$ 10" e
 * "de R$5 a R$10" continuam texto. Para escrever um cifrão perto de fórmulas, use \$.
 */
const FORMULA =
  /(?<!\\)\$\$([\s\S]+?)(?<!\\)\$\$|(?<!\\)\$(?!\s)((?:\\.|[^$\\\n])+?)(?<!\s)\$(?!\d)/g;

/** Separa o texto das fórmulas, na ordem em que aparecem. */
export function splitMath(source: string): MathPart[] {
  const parts: MathPart[] = [];
  const addText = (text: string) => {
    if (text) parts.push({ text: text.replaceAll("\\$", "$"), math: null });
  };
  let end = 0;
  for (const match of source.matchAll(FORMULA)) {
    const [whole, block, inline] = match;
    // A fórmula em destaque já ocupa uma linha: as quebras em volta dela sobrariam.
    let before = source.slice(end, match.index);
    if (block !== undefined) before = before.replace(/\n$/, "");
    addText(before);
    parts.push(
      block === undefined
        ? { text: inline, math: "inline" }
        : { text: block.trim(), math: "block" },
    );
    end = match.index + whole.length;
    if (block !== undefined && source[end] === "\n") end += 1;
  }
  addText(source.slice(end));
  return parts;
}

export function hasMath(source: string): boolean {
  return splitMath(source).some((part) => part.math !== null);
}
