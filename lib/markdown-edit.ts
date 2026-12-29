/*
 * O que os botões do editor do blog fazem com o texto. Cada função recebe o campo como está
 * e diz que trecho trocar, por qual texto, e o que deixar selecionado depois.
 */

export interface TextSelection {
  value: string;
  start: number;
  end: number;
}

export interface TextEdit {
  from: number;
  to: number;
  text: string;
  /** Seleção depois da troca, contada a partir de `from`. */
  select: [number, number];
}

/**
 * Marcas em volta do trecho selecionado, como `**` no negrito. Sem seleção, entra um exemplo
 * no lugar; com as marcas já postas, elas saem.
 */
export function surround(
  { value, start, end }: TextSelection,
  before: string,
  after: string,
  example: string,
): TextEdit {
  const chosen = value.slice(start, end);
  // Marca colada em espaço não vale no Markdown: os espaços das pontas ficam de fora.
  const from = start + (chosen.length - chosen.trimStart().length);
  const text = chosen.trim() || example;
  const to = chosen.trim() ? from + text.length : from;

  const isMarked =
    value.slice(0, from).endsWith(before) && value.slice(to).startsWith(after);
  if (chosen.trim() && isMarked) {
    return {
      from: from - before.length,
      to: to + after.length,
      text,
      select: [0, text.length],
    };
  }
  return {
    from,
    to,
    text: before + text + after,
    select: [before.length, before.length + text.length],
  };
}

/** Marca no começo de cada linha selecionada, como `- ` nas listas. De novo, ela sai. */
export function prefixLines(
  { value, start, end }: TextSelection,
  prefix: string,
  example: string,
): TextEdit {
  // Quem seleciona uma linha inteira costuma levar junto a quebra do fim.
  const lastChar = end > start && value[end - 1] === "\n" ? end - 1 : end;
  const from = value.slice(0, start).lastIndexOf("\n") + 1;
  const lineEnd = value.indexOf("\n", lastChar);
  const to = lineEnd < 0 ? value.length : lineEnd;

  const lines = (value.slice(from, to).trim() ? value.slice(from, to) : example).split("\n");
  const isMarked = lines.every((line) => !line.trim() || line.startsWith(prefix));
  const text = lines
    .map((line) => {
      if (!line.trim()) return line;
      return isMarked ? line.slice(prefix.length) : prefix + line;
    })
    .join("\n");
  const skipped = lines.length === 1 && !isMarked ? prefix.length : 0;
  return { from, to, text, select: [skipped, text.length] };
}

/** Link com o endereço selecionado, pronto para colar por cima. */
export function linkEdit({ value, start, end }: TextSelection): TextEdit {
  const chosen = value.slice(start, end).trim();
  if (/^https?:\/\/\S+$/.test(chosen)) {
    const label = "texto do link";
    return {
      from: start,
      to: end,
      text: `[${label}](${chosen})`,
      select: [1, 1 + label.length],
    };
  }
  const label = chosen || "texto do link";
  const address = "https://";
  return {
    from: start,
    to: end,
    text: `[${label}](${address})`,
    select: [label.length + 3, label.length + 3 + address.length],
  };
}

/** Um bloco em um parágrafo só dele, com o cursor na linha seguinte. */
export function insertBlock(
  { value, start, end }: TextSelection,
  block: string,
): TextEdit {
  const before = value.slice(0, start).trimEnd();
  const after = value.slice(end).trimStart();
  const text = `${before && "\n\n"}${block}\n\n`;
  return {
    from: before.length,
    to: value.length - after.length,
    text,
    select: [text.length, text.length],
  };
}

/** Imagem do texto, com a descrição para quem não a vê e a legenda, se houver. */
export function imageMarkdown(
  imageId: string,
  description: string,
  caption: string,
): string {
  const oneLine = (text: string) => text.replace(/\s+/g, " ").trim();
  // Colchete na descrição e aspas na legenda fechariam a marca antes da hora.
  const alt = oneLine(description).replace(/[[\]]/g, "\\$&");
  const title = oneLine(caption).replace(/"/g, '\\"');
  return `![${alt}](imagem:${imageId}${title && ` "${title}"`})`;
}
