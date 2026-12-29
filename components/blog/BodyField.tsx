"use client";

import { useId, useRef, useState, type KeyboardEvent } from "react";
import FormulaExamples from "@/components/FormulaExamples";
import ImageForm from "@/components/blog/ImageForm";
import type { BlogImage } from "@/lib/blog";
import {
  imageMarkdown,
  insertBlock,
  linkEdit,
  prefixLines,
  surround,
  type TextEdit,
  type TextSelection,
} from "@/lib/markdown-edit";

type EditText = (selection: TextSelection) => TextEdit;

const bold: EditText = (text) => surround(text, "**", "**", "negrito");
const italic: EditText = (text) => surround(text, "_", "_", "itálico");

const BUTTONS: Array<{ label: string; edit: EditText }> = [
  { label: "Título", edit: (text) => prefixLines(text, "## ", "Título") },
  { label: "Negrito", edit: bold },
  { label: "Itálico", edit: italic },
  { label: "Lista", edit: (text) => prefixLines(text, "- ", "item") },
  { label: "Citação", edit: (text) => prefixLines(text, "> ", "citação") },
  { label: "Link", edit: linkEdit },
];

const SHORTCUTS: Record<string, EditText> = { b: bold, i: italic };

/** Limite da API (api/app/schemas/blog.py). */
const MAX_LENGTH = 40_000;

interface BodyFieldProps {
  postId: string;
  value: string;
  onChange: (value: string) => void;
  onImage: (image: BlogImage) => void;
}

/** Campo do texto, com os botões de formatação, fórmula e imagem. */
export default function BodyField({
  postId,
  value,
  onChange,
  onImage,
}: BodyFieldProps) {
  const id = useId();
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const [open, setOpen] = useState<"formula" | "imagem" | null>(null);

  function apply(editText: EditText) {
    const field = fieldRef.current;
    const { from, to, text, select } = editText({
      value: field.value,
      start: field.selectionStart,
      end: field.selectionEnd,
    });
    field.focus();
    field.setSelectionRange(from, to);
    // `insertText` é antigo, mas é o único que deixa a mudança no Ctrl+Z do navegador.
    if (!document.execCommand("insertText", false, text)) {
      field.setRangeText(text);
      onChange(field.value);
    }
    field.setSelectionRange(from + select[0], from + select[1]);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    const edit = SHORTCUTS[event.key.toLowerCase()];
    if (!edit || !(event.ctrlKey || event.metaKey) || event.altKey) return;
    event.preventDefault();
    apply(edit);
  }

  function toggle(panel: "formula" | "imagem") {
    setOpen((current) => (current === panel ? null : panel));
  }

  return (
    <div>
      <label htmlFor={id} className="rotulo-campo">
        Texto
      </label>
      <p id={`${id}-dica`} className="mt-1 text-sm text-text">
        Uma linha em branco começa outro parágrafo. Selecione um trecho e toque
        em um botão para formatar.
      </p>
      <div
        role="group"
        aria-label="Formatar"
        className="mt-2 flex flex-wrap gap-1.5"
      >
        {BUTTONS.map(({ label, edit }) => (
          <button
            key={label}
            type="button"
            onClick={() => apply(edit)}
            className="botao-mini botao-contorno"
          >
            {label}
          </button>
        ))}
        <button
          type="button"
          aria-expanded={open === "formula"}
          onClick={() => toggle("formula")}
          className="botao-mini botao-contorno"
        >
          Fórmula
        </button>
        <button
          type="button"
          aria-expanded={open === "imagem"}
          onClick={() => toggle("imagem")}
          className="botao-mini botao-contorno"
        >
          Imagem
        </button>
      </div>

      {open === "formula" && (
        <div className="cartao-item mt-2 p-4 text-sm text-text">
          <p>
            A fórmula vai entre dois cifrões. Com dois de cada lado, como em{" "}
            <code className="font-mono">$$x^2 = 2$$</code>, ela fica em uma linha
            só dela. Toque em um exemplo para colocá-lo no texto.
          </p>
          <FormulaExamples
            onPick={(tex) =>
              apply(({ start, end }) => ({
                from: start,
                to: end,
                text: `$${tex}$`,
                select: [1, 1 + tex.length],
              }))
            }
          />
        </div>
      )}
      {open === "imagem" && (
        <ImageForm
          postId={postId}
          onAdded={(image, description, caption) => {
            onImage(image);
            apply((text) =>
              insertBlock(text, imageMarkdown(image.id, description, caption)),
            );
            setOpen(null);
          }}
        />
      )}

      <textarea
        ref={fieldRef}
        id={id}
        rows={22}
        maxLength={MAX_LENGTH}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={handleKeyDown}
        aria-describedby={`${id}-dica`}
        className="campo-compacto mt-2 block resize-y leading-relaxed"
      />
    </div>
  );
}
