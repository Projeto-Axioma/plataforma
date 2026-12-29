"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import type { BlogPostStatus, EditorPost } from "@/lib/blog";
import { longDateText } from "@/lib/date-time";

interface PostStatusCardProps {
  post: EditorPost;
  isAdm: boolean;
  canDelete: boolean;
  busy: boolean;
  /** `reviewNote`: o recado de quem devolve o texto. */
  onMove: (status: BlogPostStatus, reviewNote?: string) => void;
  onDelete: () => void;
}

/** Em que pé está o texto, o que isso quer dizer e o que dá para fazer. */
export default function PostStatusCard({
  post,
  isAdm,
  canDelete,
  busy,
  onMove,
  onDelete,
}: PostStatusCardProps) {
  const [returning, setReturning] = useState(false);
  const { status } = post;

  const { heading, explanation } = {
    rascunho: {
      heading: "Rascunho",
      explanation: isAdm
        ? "Só a equipe vê. Quando estiver pronto, publique ou peça a outro ADM para ler antes."
        : "Só a equipe vê. Quando estiver pronto, envie para um ADM ler e publicar.",
    },
    em_revisao: {
      heading: "À espera de revisão",
      explanation: isAdm
        ? "Leia, corrija o que precisar e publique, ou devolva com um recado."
        : "Um ADM vai ler e publicar. Até lá, você ainda pode mudar o texto.",
    },
    publicado: {
      heading: `No ar desde ${longDateText(post.published_at)}`,
      explanation: isAdm
        ? "Ao salvar, a mudança vai direto para o site."
        : "Para mudar alguma coisa, fale com um ADM.",
    },
  }[status];

  function handleReturn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setReturning(false);
    onMove("rascunho", String(data.get("recado")));
  }

  return (
    <section aria-label="Situação do texto" className="cartao p-5 sm:p-6">
      <p className="font-display text-xl font-semibold text-text">{heading}</p>
      <p className="mt-1.5 text-base leading-relaxed text-text">
        {explanation}
      </p>
      {post.review_note && (
        <p className="aviso aviso-atencao mt-4 whitespace-pre-line text-base">
          <strong className="font-semibold">Recado da revisão:</strong>{" "}
          {post.review_note}
        </p>
      )}

      {returning ? (
        <form onSubmit={handleReturn} className="mt-4 max-w-2xl">
          <label>
            <span className="rotulo-campo mb-1.5">
              O que falta ou precisa mudar
            </span>
            <textarea
              name="recado"
              required
              autoFocus
              rows={3}
              maxLength={1000}
              className="campo-compacto resize-y"
            />
          </label>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="submit" className="botao-mini botao-principal">
              Devolver
            </button>
            <button
              type="button"
              onClick={() => setReturning(false)}
              className="botao-mini botao-contorno"
            >
              Cancelar
            </button>
          </div>
        </form>
      ) : (
        <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3 empty:hidden">
          {status === "publicado" && (
            <Link
              href={`/postulado/${post.slug}`}
              className="botao botao-pequeno botao-principal"
            >
              Ver no site
            </Link>
          )}
          {isAdm && status !== "publicado" && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm(
                    "Publicar no site? Qualquer pessoa vai poder ler o texto.",
                  )
                ) {
                  onMove("publicado");
                }
              }}
              className="botao botao-pequeno botao-principal"
            >
              Publicar
            </button>
          )}
          {status === "rascunho" && (
            <button
              type="button"
              disabled={busy}
              onClick={() => onMove("em_revisao")}
              className={`botao botao-pequeno ${
                isAdm ? "botao-contorno" : "botao-principal"
              }`}
            >
              Enviar para revisão
            </button>
          )}
          {status === "em_revisao" &&
            (isAdm ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => setReturning(true)}
                className="botao botao-pequeno botao-contorno"
              >
                Devolver com um recado
              </button>
            ) : (
              <button
                type="button"
                disabled={busy}
                onClick={() => onMove("rascunho")}
                className="botao botao-pequeno botao-contorno"
              >
                Voltar a rascunho
              </button>
            ))}
          {isAdm && status === "publicado" && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm(
                    "Tirar o texto do ar? O endereço dele para de funcionar até alguém publicar de novo.",
                  )
                ) {
                  onMove("rascunho");
                }
              }}
              className="botao botao-pequeno botao-contorno"
            >
              Tirar do ar
            </button>
          )}
          {canDelete && status !== "publicado" && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm(`Apagar "${post.title}"? Não dá para desfazer.`)
                ) {
                  onDelete();
                }
              }}
              className="link-texto text-base"
            >
              Apagar texto
            </button>
          )}
        </div>
      )}
    </section>
  );
}
