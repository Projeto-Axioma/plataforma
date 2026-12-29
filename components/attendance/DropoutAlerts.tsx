"use client";

import Link from "next/link";
import { useState } from "react";
import {
  createTeamTask,
  errorText,
  type CourseRosterStudent,
} from "@/lib/api";
import { numberText } from "@/lib/text";

/** Quem faltou a duas aulas seguidas, com um botão que cria a tarefa de contato. */
export default function DropoutAlerts({
  alerts,
  courseName,
}: {
  alerts: CourseRosterStudent[];
  courseName: string;
}) {
  const [busy, setBusy] = useState(false);
  const [createdFor, setCreatedFor] = useState<string[]>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleCreateTask(student: CourseRosterStudent) {
    setBusy(true);
    setErrorMessage(null);
    try {
      await createTeamTask({
        title: `Contato de evasão: ${student.full_name}`,
        category: "acompanhamento",
        priority: "alta",
        description: `Aluno(a) ${student.full_name} (${student.email}) atingiu 2 sábados seguidos de falta em ${courseName}. Frequência atual: ${numberText(student.frequency_pct)}%.`,
      });
      setCreatedFor((ids) => [...ids, student.student_user_id]);
    } catch (error) {
      setErrorMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      aria-labelledby="titulo-evasao"
      className="painel border-l-4 border-l-fisica p-5 sm:p-6"
    >
      <h2
        id="titulo-evasao"
        className="font-display text-xl font-semibold text-text"
      >
        Faltaram a duas aulas seguidas
      </h2>
      <ul className="mt-3 divide-y divide-secondary/15 text-base text-text">
        {alerts.map((student) => (
          <li
            key={student.student_user_id}
            className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-3"
          >
            <p className="min-w-0 [overflow-wrap:anywhere]">
              {student.full_name} ({student.email}), com{" "}
              {numberText(student.frequency_pct)}% de frequência
            </p>
            {createdFor.includes(student.student_user_id) ? (
              <p role="status">
                Tarefa criada.{" "}
                <Link href="/painel/tarefas" className="link-texto">
                  Abrir em Tarefas
                </Link>
              </p>
            ) : (
              <button
                type="button"
                disabled={busy}
                onClick={() => handleCreateTask(student)}
                className="botao-mini botao-contorno"
              >
                Criar tarefa de contato
              </button>
            )}
          </li>
        ))}
      </ul>
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-3">
          {errorMessage}
        </p>
      )}
    </section>
  );
}
