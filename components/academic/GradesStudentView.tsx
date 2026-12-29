"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ASSESSMENT_KIND_LABELS } from "@/lib/academic-labels";
import { safeHttpUrl } from "@/lib/safe-url";
import {
  ApiError,
  getMyGrades,
  updateCertificatePreference,
  type StudentGradesMeResponse,
} from "@/lib/api";
import { numberText } from "@/lib/text";

export default function GradesStudentView() {
  const [data, setData] = useState<StudentGradesMeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [savingPref, setSavingPref] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getMyGrades()
      .then((res) => {
        if (!active) return;
        setData(res);
        setLoading(false);
      })
      .catch((error) => {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar seu boletim.",
        );
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleToggleCertificateCr(nextValue: boolean) {
    const previousValue = data?.include_cr_in_certificate ?? false;
    setFeedback(null);
    setErrorMessage(null);
    setData((prev) =>
      prev ? { ...prev, include_cr_in_certificate: nextValue } : prev,
    );
    setSavingPref(true);
    try {
      const updated = await updateCertificatePreference(nextValue);
      setData(updated);
      setFeedback(
        updated.include_cr_in_certificate
          ? "Pedido registrado: sua nota média (CR) aparecerá no certificado."
          : "Pedido retirado: sua nota média (CR) não aparecerá no certificado.",
      );
    } catch (error) {
      setData((prev) =>
        prev ? { ...prev, include_cr_in_certificate: previousValue } : prev,
      );
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível salvar sua preferência.",
      );
    } finally {
      setSavingPref(false);
    }
  }

  if (loading) {
    return (
      <p className="text-sm text-secondary/75">
        Carregando boletim...
      </p>
    );
  }

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          role="status"
          className="rounded-tr-[1.25rem] border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      {data && (
        <>
          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="font-display text-xl font-semibold text-text">
                  Nota média no certificado (Seções 5 e 8 do Regulamento)
                </h2>
                <p className="mt-1 text-sm text-text/80">
                  Você pode pedir que a sua nota média (CR) apareça no certificado
                  de participação. Sem o pedido, o certificado traz só a
                  frequência.
                </p>
              </div>
              <label className="flex cursor-pointer items-center gap-3 rounded-tr-[1.25rem] border border-secondary/20 bg-surface px-4 py-2.5 text-sm font-semibold text-secondary">
                <input
                  type="checkbox"
                  disabled={savingPref}
                  checked={data.include_cr_in_certificate}
                  onChange={(event) =>
                    handleToggleCertificateCr(event.target.checked)
                  }
                  className="h-4 w-4 accent-primary"
                />
                Pedir CR no certificado
              </label>
            </div>
          </section>

          {data.courses.length === 0 ? (
            <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 text-sm text-text/75">
              Você ainda não possui vínculo ativo em uma turma nesta edição.
            </section>
          ) : (
            data.courses.map((course) => (
              <section
                key={course.course_id}
                className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
              >
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-4">
                  <div>
                    <h2 className="font-display text-2xl font-semibold text-text">
                      {course.course_name}
                    </h2>
                    <p className="mt-1 text-sm text-secondary">
                      Boletim detalhado
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-3">
                    <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface px-4 py-2 text-right">
                      <span className="block text-sm text-secondary/70">
                        Média atual
                      </span>
                      <span className="font-display text-xl font-semibold text-secondary">
                        {course.weighted_average !== null
                          ? numberText(course.weighted_average)
                          : "—"}
                      </span>
                    </div>
                    <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface px-4 py-2 text-right">
                      <span className="block text-sm text-secondary/70">
                        Frequência
                      </span>
                      <span className="font-display text-xl font-semibold text-secondary">
                        {numberText(course.frequency_pct)}%
                      </span>
                    </div>
                  </div>
                </div>

                {course.assessments.length === 0 ? (
                  <p className="mt-4 text-sm text-text/75">
                    Nenhuma avaliação cadastrada nesta turma ainda.
                  </p>
                ) : (
                  <div className="mt-4 space-y-3">
                    {course.assessments.map((item) => {
                      const qEntries = Object.entries(
                        item.question_scores_json,
                      );
                      return (
                        <article
                          key={item.assessment_id}
                          className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-3">
                            <div>
                              <h3 className="font-display text-base font-semibold text-text">
                                {item.title}
                              </h3>
                              <p className="mt-1 text-sm text-secondary">
                                {ASSESSMENT_KIND_LABELS[item.kind]}, peso{" "}
                                {item.weight}
                              </p>
                            </div>

                            <div className="text-right">
                              <span className="font-display text-xl font-semibold text-secondary">
                                {item.score !== null
                                  ? numberText(item.score)
                                  : item.score_withheld
                                    ? "Ainda não liberada"
                                    : "Pendente"}
                              </span>
                              <span className="ml-1 text-sm tabular-nums text-secondary/70">
                                / {numberText(item.max_score)}
                              </span>
                            </div>
                          </div>

                          {qEntries.length > 0 && (
                            <div className="mt-3 flex flex-wrap gap-2">
                              {qEntries.map(([qKey, qScore]) => (
                                <span
                                  key={qKey}
                                  className="rounded-tr-[0.95rem] border border-secondary/15 bg-surface px-2.5 py-1 font-mono text-sm text-secondary"
                                >
                                  {qKey}: {numberText(Number(qScore))}
                                </span>
                              ))}
                            </div>
                          )}

                          {item.feedback && (
                            <p className="mt-2.5 text-sm text-text/80">
                              <strong>Comentário:</strong> {item.feedback}
                            </p>
                          )}

                          <div className="mt-3 border-t border-secondary/10 pt-2.5 text-sm">
                            {item.activity_id ? (
                              <Link
                                href={`/painel/atividades/${item.activity_id}`}
                                className="font-semibold text-secondary underline decoration-secondary/50 underline-offset-4 hover:text-secondary"
                              >
                                Abrir a atividade online
                              </Link>
                            ) : item.answer_key_released && safeHttpUrl(item.answer_key_url) ? (
                              <a
                                href={safeHttpUrl(item.answer_key_url)}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="font-semibold text-secondary underline decoration-secondary/50 underline-offset-4 hover:text-secondary"
                              >
                                Acessar gabarito liberado
                              </a>
                            ) : (
                              <span className="text-sm text-secondary/80">
                                Gabarito ainda não liberado pelo docente.
                              </span>
                            )}
                          </div>
                        </article>
                      );
                    })}
                  </div>
                )}
              </section>
            ))
          )}
        </>
      )}
    </div>
  );
}
