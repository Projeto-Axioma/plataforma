"use client";

import { useCallback, useState, type FormEvent } from "react";
import CoursePicker from "@/components/academic/CoursePicker";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import SessionRoll from "@/components/attendance/SessionRoll";
import { ParteCarregando } from "@/components/painel/PainelUI";
import {
  createClassSession,
  errorText,
  listCourseSessions,
  type AcademicCourseSummary,
  type ClassSessionPublic,
} from "@/lib/api";
import { dateText, toLocalInputValue } from "@/lib/date-time";
import { useLoaded } from "@/lib/use-loaded";

export default function AttendanceStaffWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ADM", "MEMBRO"]}
      friso={0}
      title="Chamada"
      subtitle="Os alunos marcam a presença pelo celular, com o QR Code da sala, e você lança à mão quem precisar. As duas marcações entram na mesma lista."
    >
      {() => (
        <CoursePicker>{(course) => <CourseRolls course={course} />}</CoursePicker>
      )}
    </PortalSectionFrame>
  );
}

function CourseRolls({ course }: { course: AcademicCourseSummary }) {
  const {
    data: sessions,
    errorMessage,
    reload,
  } = useLoaded(useCallback(() => listCourseSessions(course.id), [course.id]));
  const [chosenId, setChosenId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  if (!sessions) {
    return <ParteCarregando erro={errorMessage} aoTentar={reload} />;
  }

  // A aula de hoje é a que está com a chamada aberta.
  const session =
    sessions.find((item) => item.id === chosenId) ??
    sessions.find((item) => item.status === "aberta") ??
    sessions[0];

  async function handleCreated(created: ClassSessionPublic) {
    await reload();
    setChosenId(created.id);
    setCreating(false);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        {session && (
          <div className="min-w-0 max-w-md basis-72 grow">
            <label htmlFor="aula" className="rotulo-campo mb-1.5">
              Aula
            </label>
            <select
              id="aula"
              value={session.id}
              onChange={(event) => setChosenId(event.target.value)}
              className="campo-compacto"
            >
              {sessions.map((item) => (
                <option key={item.id} value={item.id}>
                  {dateText(item.session_date)}, {item.topic}
                  {item.status === "aberta" ? " (aberta)" : ""}
                </option>
              ))}
            </select>
          </div>
        )}
        {!creating && (
          <button
            type="button"
            onClick={() => setCreating(true)}
            className={`botao botao-pequeno ${session ? "botao-contorno" : "botao-principal"}`}
          >
            Nova aula
          </button>
        )}
      </div>

      {creating && (
        <NewSessionForm
          courseId={course.id}
          onCreated={handleCreated}
          onCancel={() => setCreating(false)}
        />
      )}

      {session && (
        <SessionRoll
          key={session.id}
          sessionId={session.id}
          courseName={course.name}
          onClosed={reload}
        />
      )}
    </div>
  );
}

function NewSessionForm({
  courseId,
  onCreated,
  onCancel,
}: {
  courseId: string;
  onCreated: (session: ClassSessionPublic) => Promise<void>;
  onCancel: () => void;
}) {
  const [date, setDate] = useState(() =>
    toLocalInputValue(new Date().toISOString()).slice(0, 10),
  );
  const [topic, setTopic] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setErrorMessage(null);
    try {
      await onCreated(
        await createClassSession(courseId, { session_date: date, topic }),
      );
    } catch (error) {
      setErrorMessage(errorText(error));
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      aria-labelledby="titulo-nova-aula"
      className="cartao p-5 sm:p-6"
    >
      <h2
        id="titulo-nova-aula"
        className="font-display text-xl font-semibold text-text"
      >
        Nova aula
      </h2>
      <div className="mt-4 flex flex-wrap items-end gap-4">
        <div>
          <label htmlFor="data-da-aula" className="rotulo-campo mb-1.5">
            Data
          </label>
          <input
            id="data-da-aula"
            type="date"
            required
            value={date}
            onChange={(event) => setDate(event.target.value)}
            className="campo-compacto w-auto"
          />
        </div>
        <div className="min-w-0 max-w-md basis-64 grow">
          <label htmlFor="tema-da-aula" className="rotulo-campo mb-1.5">
            Tema
          </label>
          <input
            id="tema-da-aula"
            type="text"
            required
            minLength={2}
            autoFocus
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            className="campo-compacto"
          />
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={busy}
            className="botao botao-pequeno botao-principal"
          >
            Criar aula
          </button>
          <button
            type="button"
            onClick={onCancel}
            className="link-texto px-2 text-base"
          >
            Cancelar
          </button>
        </div>
      </div>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMessage}
        </p>
      )}
    </form>
  );
}
