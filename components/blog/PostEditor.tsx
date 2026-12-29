"use client";

import { useRouter } from "next/navigation";
import {
  useDeferredValue,
  useEffect,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";
import BodyField from "@/components/blog/BodyField";
import PostArticle from "@/components/blog/PostArticle";
import PostStatusCard from "@/components/blog/PostStatusCard";
import { ApiError, errorText, type AuthUser } from "@/lib/api";
import {
  BLOG_AREA_LABELS,
  changeBlogPostStatus,
  deleteBlogPost,
  draftImageUrl,
  refreshPublicPost,
  saveBlogPost,
  type BlogArea,
  type BlogPostContent,
  type BlogPostStatus,
  type EditorPost,
} from "@/lib/blog";
import { readDraftCopy, writeDraftCopy } from "@/lib/draft-copy";

const LOGIN_EXPIRED =
  "Seu login venceu. Entre de novo em outra aba e salve outra vez: o texto continua aqui.";

/** O que deu errado e, se havia algo por salvar, onde ele ficou. */
function problemText(error: unknown, isDirty: boolean): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return LOGIN_EXPIRED;
    if (error.status === 409 && isDirty) {
      return `${error.message} O que você escreveu fica guardado neste navegador.`;
    }
  }
  return errorText(error);
}

function contentOf(post: EditorPost): BlogPostContent {
  const { title, summary, body, area, author_name, author_about } = post;
  return { title, summary, body, area, author_name, author_about };
}

function isSame(one: BlogPostContent, other: BlogPostContent): boolean {
  return Object.keys(one).every((field) => one[field] === other[field]);
}

const MOVED_MESSAGES = {
  em_revisao: "Enviado. Os ADMs veem no painel que o texto espera revisão.",
  publicado: "Publicado. O texto já está no site.",
  rascunho: "O texto voltou a ser rascunho.",
} satisfies Record<BlogPostStatus, string>;

interface PostEditorProps {
  post: EditorPost;
  onPost: Dispatch<SetStateAction<EditorPost>>;
  user: AuthUser;
}

/** Tela de escrever: situação do texto, campos e, ao lado, a página como vai aparecer. */
export default function PostEditor({ post, onPost, user }: PostEditorProps) {
  const router = useRouter();
  const formRef = useRef<HTMLFormElement>(null);
  const isAdm = user.role === "ADM";
  const isLive = post.status === "publicado";
  const canWrite = isAdm || !isLive;

  // O que ficou neste navegador de uma vez em que a pessoa saiu sem salvar.
  const [leftover, setLeftover] = useState(() => {
    const copy = canWrite ? readDraftCopy(post.id) : null;
    return copy && !isSame(copy.content, contentOf(post)) ? copy : null;
  });
  const [content, setContent] = useState(() =>
    leftover?.version === post.version ? leftover.content : contentOf(post),
  );
  const [view, setView] = useState<"escrever" | "previa">("escrever");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const isDirty = canWrite && !isSame(content, contentOf(post));
  const recovered = leftover?.version === post.version;
  // A prévia espera a digitação, que não pode engasgar em texto longo.
  const preview = useDeferredValue(content);

  useEffect(() => {
    // A cópia que a pessoa achou fica até ela decidir o que fazer. A de quem não pode mais
    // mudar o texto, porque ele foi ao ar, também.
    if (!canWrite || (!isDirty && leftover)) return;
    writeDraftCopy(
      post.id,
      isDirty ? { version: post.version, content } : null,
    );
  }, [post.id, post.version, content, canWrite, isDirty, leftover]);

  useEffect(() => {
    if (!isDirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [isDirty]);

  function change(changes: Partial<BlogPostContent>) {
    setContent((current) => ({ ...current, ...changes }));
  }

  async function run(action: () => Promise<string>) {
    // Título em branco: o navegador aponta o campo, que precisa estar à vista.
    if (formRef.current && !formRef.current.checkValidity()) {
      setView("escrever");
      requestAnimationFrame(() => formRef.current.reportValidity());
      return;
    }
    setBusy(true);
    setFeedback(null);
    setProblem(null);
    try {
      setFeedback(await action());
    } catch (error) {
      setProblem(problemText(error, isDirty));
    } finally {
      setBusy(false);
    }
  }

  /** Grava o que mudou e devolve o texto como ficou no site. */
  async function save(): Promise<EditorPost> {
    if (!isDirty) return post;
    const saved = await saveBlogPost(post, content);
    onPost(saved);
    setLeftover(null);
    // O que a pessoa escreveu enquanto salvava continua por salvar.
    setContent((current) => (current === content ? contentOf(saved) : current));
    return saved;
  }

  function handleSave() {
    run(async () => {
      await save();
      if (!isLive) return "Salvo.";
      // Com as imagens de antes: a que saiu do texto sai também do site.
      await refreshPublicPost(post, "mudou");
      return "Salvo. O site já mostra a mudança.";
    });
  }

  function handleMove(status: BlogPostStatus, reviewNote?: string) {
    run(async () => {
      const moved = await changeBlogPostStatus(await save(), status, reviewNote);
      onPost(moved);
      if (status === "publicado") await refreshPublicPost(moved, "entrou");
      if (isLive) await refreshPublicPost(moved, "saiu");
      return MOVED_MESSAGES[status];
    });
  }

  function handleDelete() {
    run(async () => {
      await deleteBlogPost(post.id);
      writeDraftCopy(post.id, null);
      router.push("/painel/postulado");
      return "Apagado.";
    });
  }

  return (
    <div
      onKeyDown={(event) => {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
          event.preventDefault();
          if (isDirty && !busy) handleSave();
        }
      }}
    >
      <PostStatusCard
        post={post}
        isAdm={isAdm}
        canDelete={isAdm || post.created_by_id === user.id}
        busy={busy}
        onMove={handleMove}
        onDelete={handleDelete}
      />
      {leftover && (
        <div className="aviso aviso-atencao mt-4 flex flex-wrap items-center gap-x-5 gap-y-3 text-base">
          <p>
            {recovered
              ? "Recuperamos o que você tinha escrito aqui e não salvou."
              : "Este navegador guarda mudanças suas que não foram salvas, feitas antes da versão atual do texto."}
          </p>
          <span className="flex flex-wrap gap-2">
            {!recovered && (
              <button
                type="button"
                onClick={() => {
                  setContent(leftover.content);
                  setLeftover(null);
                }}
                className="botao-mini botao-contorno"
              >
                Usar as minhas mudanças
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                if (recovered) setContent(contentOf(post));
                setLeftover(null);
              }}
              className="botao-mini botao-contorno"
            >
              Descartar
            </button>
          </span>
        </div>
      )}

      {canWrite && (
        <div
          role="group"
          aria-label="Mostrar"
          className="mt-6 flex gap-2 lg:hidden"
        >
          {(["escrever", "previa"] as const).map((option) => (
            <button
              key={option}
              type="button"
              aria-pressed={view === option}
              onClick={() => setView(option)}
              className={`botao-mini ${
                view === option ? "botao-principal" : "botao-contorno"
              }`}
            >
              {option === "escrever" ? "Escrever" : "Ver como fica"}
            </button>
          ))}
        </div>
      )}

      <div
        className={`mt-6 grid gap-8 ${canWrite ? "lg:grid-cols-2 lg:gap-10" : ""}`}
      >
        {canWrite && (
          <form
            ref={formRef}
            onSubmit={(event) => {
              event.preventDefault();
              handleSave();
            }}
            className={`min-w-0 space-y-5 ${view === "previa" ? "hidden lg:block" : ""}`}
          >
            <label className="block">
              <span className="rotulo-campo mb-1.5">Título</span>
              <input
                type="text"
                required
                minLength={3}
                maxLength={140}
                value={content.title}
                onChange={(event) => change({ title: event.target.value })}
                className="campo-compacto"
              />
            </label>
            <BodyField
              postId={post.id}
              value={content.body}
              onChange={(body) => change({ body })}
              onImage={(image) =>
                onPost((current) => ({
                  ...current,
                  images: [...current.images, image],
                }))
              }
            />
            <label className="block">
              <span className="rotulo-campo">Resumo</span>
              <span className="mt-1 mb-1.5 block text-sm text-text">
                Uma ou duas frases. Aparece na lista de textos e para quem recebe
                o link.
              </span>
              <textarea
                rows={3}
                maxLength={300}
                value={content.summary}
                onChange={(event) => change({ summary: event.target.value })}
                className="campo-compacto block resize-y"
              />
            </label>
            <label className="block">
              <span className="rotulo-campo mb-1.5">Área</span>
              <select
                value={content.area}
                onChange={(event) =>
                  change({ area: event.target.value as BlogArea })
                }
                className="campo-compacto"
              >
                {Object.entries(BLOG_AREA_LABELS).map(([area, label]) => (
                  <option key={area} value={area}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="rotulo-campo">Quem assina</span>
              <span className="mt-1 mb-1.5 block text-sm text-text">
                O nome fica público. Se a pessoa for menor de idade, combine antes
                com o responsável.
              </span>
              <input
                type="text"
                maxLength={120}
                value={content.author_name}
                onChange={(event) => change({ author_name: event.target.value })}
                className="campo-compacto"
              />
            </label>
            <label className="block">
              <span className="rotulo-campo">Sobre quem assina (se quiser)</span>
              <span className="mt-1 mb-1.5 block text-sm text-text">
                Vem depois do nome. Exemplo: aluna do curso de Análise.
              </span>
              <input
                type="text"
                maxLength={160}
                value={content.author_about}
                onChange={(event) =>
                  change({ author_about: event.target.value })
                }
                className="campo-compacto"
              />
            </label>
          </form>
        )}

        <section
          aria-label="Como vai aparecer"
          className={`min-w-0 ${
            canWrite && view === "escrever" ? "hidden lg:block" : ""
          }`}
        >
          <div
            tabIndex={canWrite ? 0 : undefined}
            className={`border border-secondary/25 bg-surface p-5 sm:p-7 ${
              canWrite
                ? "lg:sticky lg:top-24 lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto"
                : ""
            }`}
          >
            <PostArticle
              post={{ ...post, ...preview, published_at: null }}
              imageUrl={draftImageUrl}
            />
          </div>
        </section>
      </div>

      {(canWrite || feedback || problem) && (
        <div className="sticky bottom-0 z-10 mt-8 border-t-2 border-secondary bg-surface py-3">
          {problem && (
            <p role="alert" className="aviso aviso-erro mb-3">
              {problem}{" "}
              {problem === LOGIN_EXPIRED && (
                <a href="/entrar" target="_blank" className="link-texto">
                  Abrir o login em outra aba
                </a>
              )}
            </p>
          )}
          <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-2">
            <p role="status" className="text-base text-secondary">
              {isDirty ? "Há mudanças sem salvar." : (feedback ?? "Tudo salvo.")}
            </p>
            {canWrite && (
              <button
                type="button"
                disabled={busy || !isDirty}
                onClick={handleSave}
                className="botao botao-pequeno botao-principal"
              >
                {busy ? "Salvando..." : "Salvar"}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
