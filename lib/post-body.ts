import katex from "katex";
import { compiler, RuleType, type MarkdownToJSX } from "markdown-to-jsx/react";
import { createElement as h, type ReactNode } from "react";
import type { BlogImage } from "./blog.ts";
import { replaceMath, type MathPart } from "./math-text.ts";
import { safeHttpUrl } from "./safe-url.ts";

/*
 * Do texto escrito no painel para a página do Postulado. O texto é Markdown com duas coisas
 * a mais: fórmulas entre cifrões e imagens do próprio texto, como
 * `![descrição](imagem:<id> "legenda")`. HTML escrito no texto aparece como texto.
 */

interface PostBodySource {
  body: string;
  images: BlogImage[];
}

/** As posições ímpares da divisão são código, em que o cifrão é só um cifrão. */
const CODE = /(```[\s\S]*?(?:```|$)|`[^`\n]+`)/;

/*
 * O Markdown leria `_` e `*` das fórmulas como ênfase. Elas saem antes, e no lugar de cada
 * uma fica o número dela entre caracteres que ninguém digita (área de uso privado do Unicode).
 */
const INLINE = "\uE000";
const BLOCK = "\uE001";
const END = "\uE002";
const MARK = `[${INLINE}${BLOCK}](\\d+)${END}`;
const FIRST_MARK = new RegExp(MARK);
const EVERY_MARK = new RegExp(MARK, "g");
const BLOCK_LINE = new RegExp(`\\n?([ \\t]*${BLOCK}\\d+${END})[ \\t]*\\n?`, "g");

function takeFormulas(source: string) {
  const formulas: Array<{ formula: MathPart; source: string }> = [];
  const text = source
    .split(CODE)
    .map((piece, index) =>
      index % 2 === 1
        ? piece
        : replaceMath(piece, (formula, whole) => {
            const number = formulas.push({ formula, source: whole }) - 1;
            return `${formula.math === "block" ? BLOCK : INLINE}${number}${END}`;
          }),
    )
    .join("")
    // Fórmula em destaque é um parágrafo só dela, mesmo escrita colada no texto.
    .replace(BLOCK_LINE, "\n\n$1\n\n");
  return { text, formulas };
}

function formulaHtml({ text, math }: MathPart): string {
  return katex.renderToString(text, {
    displayMode: math === "block",
    // Fórmula com erro aparece como foi escrita, em vermelho.
    throwOnError: false,
    errorColor: "var(--color-fisica)",
    strict: false,
  });
}

/** Endereço deste site ou de e-mail: abre na mesma aba. Os de fora passam por `safeHttpUrl`. */
const LOCAL_LINK = /^(\/(?!\/)|#|mailto:)/;

export function renderPostBody(
  { body, images }: PostBodySource,
  imageUrl: (imageId: string) => string,
): ReactNode {
  const { text: markdown, formulas } = takeFormulas(body);

  /** Texto com as fórmulas de volta no lugar. */
  function withFormulas(text: string, key: string | number): ReactNode {
    const pieces = text.split(FIRST_MARK);
    if (pieces.length === 1) return text;
    return pieces.map((piece, index) => {
      if (index % 2 === 0) return piece;
      const taken = formulas[Number(piece)];
      return (
        taken &&
        h("span", {
          key: `${key}-${index}`,
          dangerouslySetInnerHTML: { __html: formulaHtml(taken.formula) },
        })
      );
    });
  }

  /** Onde só cabe texto (código, descrição de imagem), a fórmula volta a ser o que era. */
  function asWritten(text = ""): string {
    return text.replace(
      EVERY_MARK,
      (_mark, number: string) => formulas[Number(number)]?.source ?? "",
    );
  }

  function image({ target, alt }: MarkdownToJSX.ImageNode, key: string | number) {
    const file = images.find(({ id }) => target === `imagem:${id}`);
    // Imagem de outro site, ou apagada: fica a descrição.
    if (!file) return asWritten(alt);
    return h("img", {
      key,
      src: imageUrl(file.id),
      alt: asWritten(alt),
      width: file.width,
      height: file.height,
      loading: "lazy",
      decoding: "async",
    });
  }

  function figure(node: MarkdownToJSX.ImageNode, key: string | number) {
    return h(
      "figure",
      { key },
      image(node, "imagem"),
      node.title &&
        h("figcaption", { key: "legenda" }, withFormulas(node.title, "legenda")),
    );
  }

  const renderRule: MarkdownToJSX.Options["renderRule"] = (
    next,
    node,
    render,
    state,
  ) => {
    const key = state.key ?? "corpo";
    switch (node.type) {
      case RuleType.text:
        return withFormulas(node.text, key);

      case RuleType.codeInline:
      case RuleType.codeBlock:
        node.text = asWritten(node.text);
        return next();

      case RuleType.heading:
        // O título da página é o h1.
        return h(
          node.level > 2 ? "h3" : "h2",
          { key, id: node.id },
          render(node.children, state),
        );

      case RuleType.link: {
        const outside = safeHttpUrl(node.target);
        const content = render(node.children, state);
        if (outside) {
          return h(
            "a",
            { key, href: outside, target: "_blank", rel: "noopener noreferrer" },
            content,
          );
        }
        return LOCAL_LINK.test(node.target ?? "")
          ? h("a", { key, href: node.target }, content)
          : content;
      }

      case RuleType.paragraph: {
        // Imagem sozinha no parágrafo ganha moldura e legenda.
        const pictures = node.children.filter(
          (child) => child.type === RuleType.image,
        );
        const onlyPictures = node.children.every(
          (child) =>
            child.type === RuleType.image ||
            child.type === RuleType.breakLine ||
            (child.type === RuleType.text && !child.text.trim()),
        );
        return pictures.length > 0 && onlyPictures
          ? pictures.map((picture, index) => figure(picture, `${key}-${index}`))
          : next();
      }

      case RuleType.image:
        return image(node, key);

      case RuleType.table:
        // Tabela larga rola no próprio espaço.
        return h("div", { key, className: "tabela-larga" }, next());

      default:
        return next();
    }
  };

  return compiler(markdown, {
    // Como em uma mensagem: Enter muda de linha, e uma linha em branco muda de parágrafo.
    breaks: true,
    disableFrontmatter: true,
    disableParsingRawHTML: true,
    forceBlock: true,
    wrapper: null,
    renderRule,
  });
}
