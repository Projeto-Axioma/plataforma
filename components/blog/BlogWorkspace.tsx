"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import { ParteCarregando } from "@/components/painel/PainelUI";
import { errorText } from "@/lib/api";
import {
  BLOG_AREA_LABELS,
  createBlogPost,
  listEditorPosts,
  type BlogPostStatus,
  type EditorPostItem,
} from "@/lib/blog";
import { dateTimeText } from "@/lib/date-time";
import { useLoaded } from "@/lib/use-loaded";

const GROUPS: Array<{ status: BlogPostStatus; title: string; empty: string }> = [
  {
    status: "em_revisao",
    title: "À espera de revisão",
    empty: "Nenhum texto à espera.",
  },
  { status: "rascunho", title: "Rascunhos", empty: "Nenhum rascunho." },
  {
    status: "publicado",
    title: "No ar",
    empty:
      "Nenhum texto publicado. O blog só aparece no menu do site depois do primeiro.",
  },
];

export default function BlogWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ADM", "MEMBRO"]}
      friso={2}
      title="Postulado"
      subtitle="O blog do Axioma. A equipe escreve e publica também textos de alunos e convidados, com o nome deles. Antes de ir ao ar, um ADM lê."
    >
      {() => <PostList />}
    </PortalSectionFrame>
  );
}

function PostList() {
  const { data: posts, errorMessage, reload } = useLoaded(listEditorPosts);
  if (!posts) {
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;
  }
  return (
    <>
      <NewPost />
      {GROUPS.map(({ status, title, empty }) => {
        const group = posts.filter((post) => post.status === status);
        return (
          <section
            key={status}
            aria-labelledby={`titulo-${status}`}
            className="cartao mt-6 p-5 sm:p-6"
          >
            <h2
              id={`titulo-${status}`}
              className="font-display text-xl font-semibold text-text"
            >
              {title}
            </h2>
            {group.length === 0 ? (
              <p className="mt-3 text-base text-text">{empty}</p>
            ) : (
              <ul className="mt-4 space-y-3">
                {group.map((post) => (
                  <PostItem key={post.id} post={post} />
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </>
  );
}

function PostItem({ post }: { post: EditorPostItem }) {
  return (
    <li className="cartao-item p-4 [overflow-wrap:anywhere]">
      <Link
        href={`/painel/postulado/${post.id}`}
        className="link-texto text-lg"
      >
        {post.title}
      </Link>
      <p className="mt-1.5 text-[0.9375rem] text-text">
        {BLOG_AREA_LABELS[post.area]}
        {post.author_name && `, por ${post.author_name}`}. Última mudança em{" "}
        {dateTimeText(post.updated_at)}.
      </p>
      {post.review_note && (
        <p className="mt-1.5 whitespace-pre-line text-[0.9375rem] text-text">
          <strong className="font-semibold">Recado da revisão:</strong>{" "}
          {post.review_note}
        </p>
      )}
    </li>
  );
}

function NewPost() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const title = String(new FormData(event.currentTarget).get("titulo"));
    setBusy(true);
    setErrorMessage(null);
    try {
      const { id } = await createBlogPost(title);
      router.push(`/painel/postulado/${id}`);
    } catch (error) {
      setErrorMessage(errorText(error));
      setBusy(false);
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="botao botao-pequeno botao-principal"
      >
        Escrever um texto
      </button>
    );
  }
  return (
    <form onSubmit={handleSubmit} className="cartao max-w-3xl p-5 sm:p-6">
      <label>
        <span className="rotulo-campo mb-1.5">
          Título (dá para mudar depois)
        </span>
        <input
          type="text"
          name="titulo"
          required
          autoFocus
          minLength={3}
          maxLength={140}
          className="campo-compacto"
        />
      </label>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMessage}
        </p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={busy}
          className="botao-mini botao-principal"
        >
          Criar rascunho
        </button>
        <button
          type="button"
          onClick={() => setOpen(false)}
          className="botao-mini botao-contorno"
        >
          Cancelar
        </button>
      </div>
    </form>
  );
}
