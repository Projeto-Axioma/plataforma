"use client";

import { useRouter } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import MathField from "@/components/MathField";
import MathText from "@/components/MathText";
import { ParteCarregando } from "@/components/painel/PainelUI";
import { errorText, type UserRole } from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";
import {
  markForumSolution,
  readForumThread,
  replyToForumQuestion,
  setForumPostRemoved,
  setForumPostReported,
  type ForumPost,
  type ForumThread,
} from "@/lib/forum";
import { countText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

function forumUrl(thread: ForumThread | null): string {
  return `/painel/duvidas${thread ? `?turma=${thread.course_id}` : ""}`;
}

/** Uma pergunta do fórum e as respostas dela. */
export default function ForumThreadWorkspace({
  questionId,
}: {
  questionId: string;
}) {
  const {
    data: thread,
    setData: setThread,
    errorMessage,
    reload,
  } = useLoaded(useCallback(() => readForumThread(questionId), [questionId]));

  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO", "MEMBRO", "ADM", "SUPERVISOR"]}
      friso={1}
      title={thread?.title ?? "Dúvida"}
      subtitle={thread ? `Fórum de ${thread.course_name}` : ""}
      parent={{ href: forumUrl(thread), texto: "Todas as dúvidas da turma" }}
    >
      {(user) =>
        thread ? (
          <Thread
            thread={thread}
            role={user.role}
            onThread={setThread}
            reload={reload}
          />
        ) : (
          <ParteCarregando erro={errorMessage} aoTentar={reload} />
        )
      }
    </PortalSectionFrame>
  );
}

interface ThreadProps {
  thread: ForumThread;
  role: UserRole;
  onThread: (thread: ForumThread) => void;
  reload: () => Promise<void>;
}

function Thread({ thread, role, onThread, reload }: ThreadProps) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const { question, replies } = thread;
  const moderates = role === "ADM" || role === "MEMBRO";
  const isStudent = role === "ALUNO";

  async function run(action: () => Promise<unknown>, message: string) {
    setBusy(true);
    setFeedback(null);
    setErrorMessage(null);
    try {
      await action();
      setFeedback(message);
    } catch (error) {
      setErrorMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  function handleReply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    run(async () => {
      onThread(await replyToForumQuestion(question.id, reply));
      setReply("");
    }, "Mensagem publicada.");
  }

  function handleSolution(post: ForumPost) {
    run(
      async () => onThread(await markForumSolution(post.id, !post.is_solution)),
      post.is_solution
        ? "A resposta não está mais marcada."
        : "Resposta marcada: a turma vê que a dúvida foi resolvida.",
    );
  }

  function handleRemoval(post: ForumPost, removed: boolean) {
    if (
      removed &&
      !window.confirm(
        post.is_mine
          ? "Apagar a sua mensagem?"
          : "Remover esta mensagem? Os alunos deixam de vê-la, e a equipe pode restaurá-la.",
      )
    ) {
      return;
    }
    run(
      async () => {
        await setForumPostRemoved(post.id, removed);
        // Sem a pergunta, a conversa não existe mais para o aluno.
        if (isStudent && post === question) router.push(forumUrl(thread));
        else await reload();
      },
      removed ? "Mensagem removida." : "Mensagem restaurada.",
    );
  }

  function handleReport(post: ForumPost) {
    if (
      !window.confirm(
        "Avisar a equipe de que esta mensagem é inadequada? Os colegas não ficam sabendo do aviso.",
      )
    ) {
      return;
    }
    run(
      () => setForumPostReported(post.id, true),
      "A equipe foi avisada e vai ver a mensagem.",
    );
  }

  function handleReportClosed(post: ForumPost) {
    run(async () => {
      await setForumPostReported(post.id, false);
      await reload();
    }, "Aviso encerrado. A mensagem continua no fórum.");
  }

  function renderPost(post: ForumPost) {
    const isQuestion = post === question;
    return (
      <article
        className={`cartao-item p-4 sm:p-5 ${
          post.is_solution ? "border-l-4 border-l-computacao" : ""
        } ${post.removed ? "opacity-75" : ""}`}
      >
        <header className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[0.9375rem]">
          <p className="[overflow-wrap:anywhere]">
            <strong className="font-semibold">
              {post.is_mine ? "Você" : post.author_name}
            </strong>{" "}
            <span className="text-secondary">
              em {dateTimeText(post.created_at)}
            </span>
          </p>
          {post.from_staff && (
            <span className="etiqueta border-primary/40 bg-primary/15 text-secondary">
              Equipe
            </span>
          )}
          {post.is_solution && (
            <span className="etiqueta border-computacao/40 bg-computacao/15 text-secondary">
              Resolveu a dúvida
            </span>
          )}
          {post.removed && (
            <span className="etiqueta border-secondary/25 text-secondary">
              Removida: os alunos não veem
            </span>
          )}
        </header>

        <p className="mt-3 max-w-3xl whitespace-pre-line text-base leading-relaxed text-text [overflow-wrap:anywhere]">
          <MathText>{post.body}</MathText>
        </p>

        {post.reported && (
          <div className="aviso aviso-atencao mt-4">
            <p>Um aluno avisou a equipe sobre esta mensagem.</p>
            {moderates && (
              <button
                type="button"
                disabled={busy}
                onClick={() => handleReportClosed(post)}
                className="botao-mini botao-contorno mt-2.5"
              >
                Está tudo bem, encerrar aviso
              </button>
            )}
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3 empty:hidden">
          {!isQuestion &&
            !post.removed &&
            (moderates || (isStudent && question.is_mine)) && (
              <button
                type="button"
                disabled={busy}
                onClick={() => handleSolution(post)}
                className="botao-mini botao-contorno"
              >
                {post.is_solution ? "Desmarcar" : "Resolveu a dúvida"}
              </button>
            )}
          {moderates && (
            <button
              type="button"
              disabled={busy}
              onClick={() => handleRemoval(post, !post.removed)}
              className="link-texto text-[0.9375rem]"
            >
              {post.removed ? "Restaurar" : "Remover"}
            </button>
          )}
          {isStudent && !post.is_mine && (
            <button
              type="button"
              disabled={busy}
              onClick={() => handleReport(post)}
              className="link-texto text-[0.9375rem]"
            >
              Avisar a equipe
            </button>
          )}
          {/* Pergunta com resposta fica: apagá-la levaria junto o que os colegas escreveram. */}
          {isStudent &&
            post.is_mine &&
            (!isQuestion || replies.length === 0) && (
              <button
                type="button"
                disabled={busy}
                onClick={() => handleRemoval(post, true)}
                className="link-texto text-[0.9375rem]"
              >
                Apagar
              </button>
            )}
        </div>
      </article>
    );
  }

  const visibleReplies = replies.filter((post) => !post.removed).length;

  return (
    <div className="max-w-4xl space-y-6">
      {renderPost(question)}

      <section aria-labelledby="titulo-respostas">
        <h2
          id="titulo-respostas"
          className="font-display text-xl font-semibold text-text"
        >
          {visibleReplies === 0
            ? "Ainda sem resposta"
            : countText(visibleReplies, "resposta", "respostas")}
        </h2>
        {isStudent &&
          question.is_mine &&
          visibleReplies > 0 &&
          !thread.solved && (
            <p className="mt-1 text-base text-text">
              Se alguma resolveu a dúvida, marque: ajuda quem tiver a mesma
              pergunta.
            </p>
          )}
        {replies.length > 0 && (
          <ul className="mt-4 space-y-3">
            {replies.map((post) => (
              <li key={post.id}>{renderPost(post)}</li>
            ))}
          </ul>
        )}
      </section>

      {feedback && (
        <p role="status" className="aviso aviso-ok">
          {feedback}
        </p>
      )}
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro">
          {errorMessage}
        </p>
      )}

      {role !== "SUPERVISOR" && !question.removed && (
        <form onSubmit={handleReply} className="cartao p-5 sm:p-6">
          <MathField
            label={
              question.is_mine ? "Completar a pergunta" : "Responder à dúvida"
            }
            value={reply}
            onChange={setReply}
            required
            minLength={2}
            maxLength={5000}
          />
          <button
            type="submit"
            disabled={busy}
            className="botao botao-pequeno botao-principal mt-4"
          >
            Publicar
          </button>
        </form>
      )}
    </div>
  );
}
