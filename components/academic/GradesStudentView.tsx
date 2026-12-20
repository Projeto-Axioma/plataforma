"use client";

import { useEffect, useState } from "react";
import { ASSESSMENT_KIND_LABELS } from "@/lib/academic-labels";
import { safeHttpUrl } from "@/lib/safe-url";
import {
  ApiError,
  getMyGrades,
  updateCertificatePreference,
  type StudentGradesMeResponse,
} from "@/lib/api";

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
    const previousValue = data?.include_cr_in_certificate ?? true;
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
          ? "Sua nota média (CR) será incluída no certificado."
          : "Sua nota média (CR) será omitida do certificado.",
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
      <p className="font-mono text-xs text-secondary/75">
        Carregando boletim...
      </p>
    );
  }

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          role="status"
          className="rounded-xl border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="rounded-xl border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      {data && (
        <>
          <section className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="font-mono text-xs uppercase tracking-wider text-primary">
                  Preferência do certificado (Seção 7 do Regulamento)
                </p>
                <p className="mt-1 text-sm text-text/80">
                  Escolha se deseja exibir sua nota média (CR) no certificado
                  emitido ao fim da edição.
                </p>
              </div>
              <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-secondary/20 bg-background px-4 py-2.5 text-xs font-semibold text-secondary">
                <input
                  type="checkbox"
                  disabled={savingPref}
                  checked={data.include_cr_in_certificate}
                  onChange={(event) =>
                    handleToggleCertificateCr(event.target.checked)
                  }
                  className="h-4 w-4 accent-primary"
                />
                Incluir CR no certificado
              </label>
            </div>
          </section>

          {data.courses.length === 0 ? (
            <section className="rounded-2xl border border-secondary/15 bg-surface p-6 text-sm text-text/75">
              Você ainda não possui vínculo ativo em uma turma nesta edição.
            </section>
          ) : (
            data.courses.map((course) => (
              <section
                key={course.course_id}
                className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-4">
                  <div>
                    <p className="font-mono text-xs uppercase tracking-wider text-primary">
                      Boletim detalhado
                    </p>
                    <h2 className="mt-1 font-display text-2xl font-bold text-secondary">
                      {course.course_name}
                    </h2>
                  </div>

                  <div className="flex flex-wrap gap-3">
                    <div className="rounded-xl border border-secondary/15 bg-background px-4 py-2 text-right">
                      <span className="block font-mono text-[10px] uppercase text-secondary/70">
                        Média atual
                      </span>
                      <span className="font-display text-xl font-bold text-secondary">
                        {course.weighted_average !== null
                          ? course.weighted_average.toFixed(2)
                          : "—"}
                      </span>
                    </div>
                    <div className="rounded-xl border border-secondary/15 bg-background px-4 py-2 text-right">
                      <span className="block font-mono text-[10px] uppercase text-secondary/70">
                        Frequência
                      </span>
                      <span className="font-display text-xl font-bold text-secondary">
                        {course.frequency_pct.toFixed(1)}%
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
                          className="rounded-xl border border-secondary/15 bg-background p-4"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-3">
                            <div>
                              <p className="font-mono text-[11px] uppercase text-primary">
                                {ASSESSMENT_KIND_LABELS[item.kind]} · Peso{" "}
                                {item.weight}
                              </p>
                              <h3 className="mt-0.5 font-display text-base font-bold text-secondary">
                                {item.title}
                              </h3>
                            </div>

                            <div className="text-right">
                              <span className="font-display text-xl font-bold text-secondary">
                                {item.score !== null
                                  ? item.score.toFixed(1)
                                  : "Pendente"}
                              </span>
                              <span className="ml-1 font-mono text-xs text-secondary/70">
                                / {item.max_score.toFixed(1)}
                              </span>
                            </div>
                          </div>

                          {qEntries.length > 0 && (
                            <div className="mt-3 flex flex-wrap gap-2">
                              {qEntries.map(([qKey, qScore]) => (
                                <span
                                  key={qKey}
                                  className="rounded-md border border-secondary/15 bg-surface px-2.5 py-1 font-mono text-xs text-secondary"
                                >
                                  {qKey}: {Number(qScore).toFixed(1)}
                                </span>
                              ))}
                            </div>
                          )}

                          {item.feedback && (
                            <p className="mt-2.5 text-xs text-text/80">
                              <strong>Comentário:</strong> {item.feedback}
                            </p>
                          )}

                          <div className="mt-3 border-t border-secondary/10 pt-2.5 text-xs">
                            {item.answer_key_released && safeHttpUrl(item.answer_key_url) ? (
                              <a
                                href={safeHttpUrl(item.answer_key_url)}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="font-semibold text-primary underline decoration-primary/50 underline-offset-4 hover:text-secondary"
                              >
                                Acessar gabarito liberado →
                              </a>
                            ) : (
                              <span className="font-mono text-[11px] text-secondary/65">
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
