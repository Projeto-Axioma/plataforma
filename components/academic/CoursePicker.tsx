"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useState, type ReactNode } from "react";
import {
  errorText,
  listAcademicCourses,
  type AcademicCourseSummary,
} from "@/lib/api";

/**
 * Escolha da turma, para as telas que mostram uma de cada vez.
 *
 * A turma fica no endereço (`?turma=`): os avisos do painel abrem direto na certa, e o Voltar
 * do navegador funciona.
 */
export default function CoursePicker({
  children,
}: {
  children: (course: AcademicCourseSummary) => ReactNode;
}) {
  const id = useId();
  const router = useRouter();
  const wanted = useSearchParams().get("turma");
  const [courses, setCourses] = useState<AcademicCourseSummary[] | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    listAcademicCourses()
      .then(setCourses)
      .catch((error) => setErrorMessage(errorText(error)));
  }, []);

  if (!courses) {
    return errorMessage ? (
      <p role="alert" className="aviso aviso-erro">
        {errorMessage}
      </p>
    ) : (
      <p role="status" className="text-base text-secondary">
        Carregando as turmas...
      </p>
    );
  }

  const course =
    courses.find((item) => item.id === wanted) ??
    courses.find((item) => item.enrolled_count > 0) ??
    courses[0];
  if (!course) {
    return (
      <p className="cartao p-6 text-base text-text">
        Sua conta ainda não está em nenhuma turma deste ciclo.
      </p>
    );
  }

  return (
    <div className="space-y-6">
      {courses.length > 1 && (
        <div>
          <label htmlFor={id} className="rotulo-campo mb-1.5">
            Turma
          </label>
          <select
            id={id}
            value={course.id}
            onChange={(event) =>
              router.replace(`?turma=${event.target.value}`, { scroll: false })
            }
            className="campo-compacto max-w-md"
          >
            {courses.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </div>
      )}
      {/* Trocar de turma recomeça a tela: nada da anterior fica para trás. */}
      <div key={course.id}>{children(course)}</div>
    </div>
  );
}
