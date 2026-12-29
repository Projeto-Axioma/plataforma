"use client";

import { useRef, useState } from "react";
import { errorText } from "@/lib/api";
import { uploadBlogImage, type BlogImage } from "@/lib/blog";

interface ImageFormProps {
  postId: string;
  onAdded: (image: BlogImage, description: string, caption: string) => void;
}

/*
 * Fica dentro do formulário do texto, e um formulário não pode ter outro dentro: por isso os
 * campos são lidos daqui, e o Enter neles não envia nada.
 */
export default function ImageForm({ postId, onAdded }: ImageFormProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [description, setDescription] = useState("");
  const [caption, setCaption] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleAdd() {
    const file = fileRef.current.files[0];
    if (!file || !description.trim()) {
      setErrorMessage("Escolha a imagem e escreva o que ela mostra.");
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      onAdded(await uploadBlogImage(postId, file), description, caption);
    } catch (error) {
      setErrorMessage(errorText(error));
      setBusy(false);
    }
  }

  return (
    <div
      role="group"
      aria-label="Nova imagem"
      onKeyDown={(event) => {
        if (
          event.key === "Enter" &&
          event.target instanceof HTMLInputElement &&
          event.target.type === "text"
        ) {
          event.preventDefault();
          handleAdd();
        }
      }}
      className="cartao-item mt-2 space-y-4 p-4"
    >
      <label className="block">
        <span className="rotulo-campo mb-1.5">
          Arquivo (JPG, PNG ou WEBP, até 10 MB)
        </span>
        <input
          ref={fileRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="block w-full text-sm text-text file:mr-3 file:border-0 file:bg-secondary file:px-4 file:py-2 file:font-display file:font-medium file:text-white"
        />
      </label>
      <label className="block">
        <span className="rotulo-campo">O que a imagem mostra</span>
        <span className="mt-1 mb-1.5 block text-sm text-text">
          Quem não enxerga a imagem ouve esta descrição.
        </span>
        <input
          type="text"
          maxLength={300}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          className="campo-compacto"
        />
      </label>
      <label className="block">
        <span className="rotulo-campo">Legenda (se quiser)</span>
        <span className="mt-1 mb-1.5 block text-sm text-text">
          Se a imagem não for sua, diga de quem é e de onde veio.
        </span>
        <input
          type="text"
          maxLength={300}
          value={caption}
          onChange={(event) => setCaption(event.target.value)}
          className="campo-compacto"
        />
      </label>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro">
          {errorMessage}
        </p>
      )}
      <button
        type="button"
        disabled={busy}
        onClick={handleAdd}
        className="botao-mini botao-principal"
      >
        {busy ? "Enviando..." : "Colocar no texto"}
      </button>
    </div>
  );
}
