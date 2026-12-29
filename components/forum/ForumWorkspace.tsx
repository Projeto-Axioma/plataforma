"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";
import CoursePicker from "@/components/academic/CoursePicker";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import MathField from "@/components/MathField";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  errorText,
  type AcademicCourseSummary,
  type UserRole,
} from "@/lib/api";
import { dateTimeText } from "@/lib/date-time";
import {
  askForumQuestion,
  listForumQuestions,
  type ForumQuestion,
} from "@/lib/forum";
import { countText } from "@/lib/text";
import { useLoaded } from "@/lib/use-loaded";

type Filter = "todas" | "sem_resposta" | "minhas" | "com_aviso";

const FILTERS: Record<
  Filter,
  {
    label: string;
    empty: string;
    includes: (question: ForumQuestion) => boolean;
  }
> = {
  todas: {
    label: "Todas",
    empty: "Ninguém perguntou nada ainda nesta turma.",
    includes: () => true,
  },
  sem_resposta: {
    label: "Sem resposta",
    empty: "Todas as perguntas têm resposta.",
    includes: (question) => question.replies_count === 0 && !question.removed,
  },
  minhas: {
    label: "Minhas",
    empty: "Você ainda não perguntou nada nesta turma.",
    includes: (question) => question.is_mine,
  },
  com_aviso: {
    label: "Com aviso de aluno",
    empty: "Nenhum aviso à espera.",
    includes: (question) => question.reported,
  },
};

export default function ForumWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO", "MEMBRO", "ADM", "SUPERVISOR"]}
      friso={1}
      title="Dúvidas da turma"
      subtitle="Pergunte o que não entendeu e responda o que souber. Cada turma tem o seu fórum, que só os colegas dela e a equipe do Axioma leem."
    >
      {(user) => (
        <CoursePicker>
          {(course) => <ForumQuestions course={course} role={user.role} />}
        </CoursePicker>
      )}
    </PortalSectionFrame>
  );
}

function ForumQuestions({
  course,
  role,
}: {
  course: AcademicCourseSummary;
  role: UserRole;
}) {
  const {
    data: questions,
    errorMessage,
    reload,
  } = useLoaded(useCallback(() => listForumQuestions(course.id), [course.id]));
  const [filter, setFilter] = useState<Filter>("todas");
  const [asking, setAsking] = useState(false);

  if (!questions) {
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;
  }

  // A supervisão só lê, e os avisos de alunos são para quem modera.
  const filters: Filter[] = ["todas", "sem_resposta"];
  if (role !== "SUPERVISOR") filters.push("minhas");
  if (questions.some(FILTERS.com_aviso.includes)) filters.push("com_aviso");
  const shown = questions.filter(FILTERS[filter].includes);

  return (
    <>
      {role !== "SUPERVISOR" &&
        (asking ? (
          <AskForm courseId={course.id} onCancel={() => setAsking(false)} />
        ) : (
          <button
            type="button"
            onClick={() => setAsking(true)}
            className="botao botao-pequeno botao-principal"
          >
            Fazer uma pergunta
          </button>
        ))}

      <section
        aria-labelledby="titulo-perguntas"
        className="cartao mt-6 p-5 sm:p-6"
      >
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <h2
            id="titulo-perguntas"
            className="font-display text-xl font-semibold text-text"
          >
            Perguntas de {course.name}
          </h2>
          <div
            role="group"
            aria-label="Quais mostrar"
            className="flex flex-wrap gap-2"
          >
            {filters.map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={filter === option}
                onClick={() => setFilter(option)}
                className={`botao-mini ${
                  filter === option ? "botao-principal" : "botao-contorno"
                }`}
              >
                {FILTERS[option].label} (
                {questions.filter(FILTERS[option].includes).length})
              </button>
            ))}
          </div>
        </div>

        {shown.length === 0 ? (
          <p className="mt-5 text-base text-text">{FILTERS[filter].empty}</p>
        ) : (
          <ul className="mt-5 space-y-3">
            {shown.map((question) => (
              <QuestionItem key={question.id} question={question} />
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

function QuestionItem({ question }: { question: ForumQuestion }) {
  return (
    <li className="cartao-item flex flex-wrap items-start justify-between gap-x-6 gap-y-2 p-4">
      <div className="min-w-0 basis-80 grow [overflow-wrap:anywhere]">
        <Link
          href={`/painel/duvidas/${question.id}`}
          className="link-texto text-lg"
        >
          {question.title}
        </Link>
        <p className="mt-1.5 text-[0.9375rem] text-text">
          {question.is_mine ? "Você" : question.author_name}, em{" "}
          {dateTimeText(question.created_at)}
        </p>
      </div>
      <p className="flex flex-wrap items-center gap-2 text-[0.9375rem] text-secondary">
        {question.has_news && (
          <span className="etiqueta border-primary/50 bg-primary/20 text-text">
            Resposta nova
          </span>
        )}
        {question.reported && (
          <span className="etiqueta border-fisica/35 bg-fisica/10 text-fisica">
            Aviso de aluno
          </span>
        )}
        {question.removed && (
          <span className="etiqueta border-secondary/25 text-secondary">
            Removida
          </span>
        )}
        {question.solved && (
          <span className="etiqueta border-computacao/40 bg-computacao/15 text-secondary">
            Resolvida
          </span>
        )}
        {question.replies_count === 0 ? (
          <span className="etiqueta border-dados/50 bg-dados/20 text-text">
            Sem resposta
          </span>
        ) : (
          <span>
            {countText(question.replies_count, "resposta", "respostas")}
          </span>
        )}
      </p>
    </li>
  );
}

function AskForm({
  courseId,
  onCancel,
}: {
  courseId: string;
  onCancel: () => void;
}) {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setErrorMessage(null);
    try {
      const thread = await askForumQuestion(courseId, title, body);
      router.push(`/painel/duvidas/${thread.question.id}`);
    } catch (error) {
      setErrorMessage(errorText(error));
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      aria-labelledby="titulo-nova-pergunta"
      className="cartao p-5 sm:p-6"
    >
      <h2
        id="titulo-nova-pergunta"
        className="font-display text-xl font-semibold text-text"
      >
        Nova pergunta
      </h2>
      <div className="mt-4 max-w-3xl space-y-4">
        <div>
          <label htmlFor="titulo-da-pergunta" className="rotulo-campo">
            Título
          </label>
          <p id="dica-titulo" className="mt-1 text-sm text-text">
            A dúvida em uma frase, para os colegas acharem depois.
          </p>
          <input
            id="titulo-da-pergunta"
            type="text"
            required
            autoFocus
            minLength={5}
            maxLength={160}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            aria-describedby="dica-titulo"
            className="campo-compacto mt-1.5"
          />
        </div>
        <MathField
          label="Sua dúvida"
          hint="Conte até onde você chegou e onde travou."
          value={body}
          onChange={setBody}
          rows={5}
          required
          minLength={2}
          maxLength={5000}
        />
        <p className="text-sm text-text">
          Seu nome aparece para a turma. Não coloque telefone, endereço nem
          outros dados pessoais: a equipe lê tudo e pode remover mensagens.
        </p>
      </div>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMessage}
        </p>
      )}
      <div className="mt-5 flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={busy}
          className="botao botao-pequeno botao-principal"
        >
          {busy ? "Publicando..." : "Publicar pergunta"}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="botao botao-pequeno botao-contorno"
        >
          Cancelar
        </button>
      </div>
    </form>
  );
}
