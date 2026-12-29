"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import SheetsSyncPanel from "@/components/academic/SheetsSyncPanel";
import { ASSESSMENT_KIND_LABELS } from "@/lib/academic-labels";
import {
  ApiError,
  createAssessment,
  getCourseGradebook,
  listAcademicCourses,
  updateAssessment,
  upsertAssessmentGrades,
  type AcademicCourseSummary,
  type AssessmentKind,
  type CourseGradebookResponse,
} from "@/lib/api";
import { numberText } from "@/lib/text";

export default function GradesStaffView() {
  const [courses, setCourses] = useState<AcademicCourseSummary[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [gradebook, setGradebook] = useState<CourseGradebookResponse | null>(
    null,
  );
  const [editingAssessmentId, setEditingAssessmentId] = useState<string>("");

  // Valores por estudante ao editar uma avaliação
  const [scoreInputs, setScoreInputs] = useState<Record<string, string>>({});
  const [questionInputs, setQuestionInputs] = useState<
    Record<string, Record<string, string>>
  >({});
  const [feedbackInputs, setFeedbackInputs] = useState<Record<string, string>>(
    {},
  );
  const [savingGrades, setSavingGrades] = useState(false);

  // Formulário nova avaliação
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<AssessmentKind>("lista");
  const [weight, setWeight] = useState(1);
  const [maxScore, setMaxScore] = useState(10);
  const [questionCount, setQuestionCount] = useState(0);
  const [answerKeyUrl, setAnswerKeyUrl] = useState("");
  const [creatingAssessment, setCreatingAssessment] = useState(false);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const populateEditorForAssessment = useCallback(
    (gb: CourseGradebookResponse, assessmentId: string) => {
      const target = gb.assessments.find((a) => a.id === assessmentId);
      if (!target) return;
      const nextScores: Record<string, string> = {};
      const nextQ: Record<string, Record<string, string>> = {};
      const nextFb: Record<string, string> = {};

      for (const student of gb.students) {
        const g = student.grades[target.id];
        nextScores[student.student_user_id] = g ? String(g.score) : "";
        nextFb[student.student_user_id] = g?.feedback ?? "";
        const qObj: Record<string, string> = {};
        for (let idx = 1; idx <= target.question_count; idx += 1) {
          const key = `Q${idx}`;
          const val = g?.question_scores_json?.[key];
          qObj[key] = val !== undefined ? String(val) : "";
        }
        nextQ[student.student_user_id] = qObj;
      }

      setEditingAssessmentId(assessmentId);
      setScoreInputs(nextScores);
      setQuestionInputs(nextQ);
      setFeedbackInputs(nextFb);
    },
    [],
  );

  const loadGradebook = useCallback(
    async (courseId: string, keepAssessmentId?: string) => {
      try {
        const gb = await getCourseGradebook(courseId);
        setGradebook(gb);
        const targetId =
          gb.assessments.find((a) => a.id === keepAssessmentId)?.id ??
          gb.assessments[0]?.id ??
          "";
        if (targetId) {
          populateEditorForAssessment(gb, targetId);
        } else {
          setEditingAssessmentId("");
        }
      } catch (error) {
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Erro ao carregar boletim da turma.",
        );
      }
    },
    [populateEditorForAssessment],
  );

  useEffect(() => {
    let active = true;

    async function init() {
      try {
        const list = await listAcademicCourses();
        if (!active) return;
        setCourses(list);
        // Quem vem de uma atividade online cai na turma dela.
        const wanted = new URLSearchParams(window.location.search).get("turma");
        const initial =
          list.find((c) => c.id === wanted) ??
          list.find((c) => c.enrolled_count > 0) ??
          list[0] ??
          null;
        if (initial) {
          setSelectedCourseId(initial.id);
          await loadGradebook(initial.id);
        }
      } catch (error) {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar as turmas.",
        );
      }
    }

    init();
    return () => {
      active = false;
    };
  }, [loadGradebook]);

  async function handleCourseChange(courseId: string) {
    setSelectedCourseId(courseId);
    setFeedback(null);
    setErrorMessage(null);
    await loadGradebook(courseId);
  }

  async function handleCreateAssessment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedCourseId) return;
    setFeedback(null);
    setErrorMessage(null);
    setCreatingAssessment(true);
    try {
      const created = await createAssessment(selectedCourseId, {
        title,
        kind,
        weight: Number(weight),
        max_score: Number(maxScore),
        question_count: Number(questionCount),
        answer_key_url: answerKeyUrl.trim() || null,
        answer_key_released: false,
      });
      setTitle("");
      setAnswerKeyUrl("");
      setFeedback(`Avaliação "${created.title}" criada com sucesso.`);
      await loadGradebook(selectedCourseId, created.id);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError ? error.message : "Erro ao criar avaliação.",
      );
    } finally {
      setCreatingAssessment(false);
    }
  }

  async function handleToggleAnswerKey(
    assessmentId: string,
    nextReleased: boolean,
  ) {
    setFeedback(null);
    setErrorMessage(null);
    try {
      await updateAssessment(assessmentId, {
        answer_key_released: nextReleased,
      });
      setFeedback(
        nextReleased
          ? "Gabarito liberado para os estudantes."
          : "Gabarito ocultado novamente.",
      );
      await loadGradebook(selectedCourseId, editingAssessmentId);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao atualizar gabarito.",
      );
    }
  }

  async function handleSaveGrades(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!gradebook || !editingAssessmentId) return;
    const assessment = gradebook.assessments.find(
      (a) => a.id === editingAssessmentId,
    );
    if (!assessment) return;

    const payloadGrades: Array<{
      student_user_id: string;
      score?: number | null;
      question_scores_json?: Record<string, number>;
      feedback?: string | null;
    }> = [];

    for (const student of gradebook.students) {
      const uid = student.student_user_id;
      if (assessment.question_count > 0) {
        const qMap: Record<string, number> = {};
        let hasAnyQ = false;
        for (const [qKey, rawVal] of Object.entries(
          questionInputs[uid] ?? {},
        )) {
          if (rawVal.trim() !== "") {
            hasAnyQ = true;
            qMap[qKey] = Number(rawVal.replace(",", "."));
          }
        }
        if (hasAnyQ) {
          payloadGrades.push({
            student_user_id: uid,
            score: null,
            question_scores_json: qMap,
            feedback: feedbackInputs[uid]?.trim() || null,
          });
        }
      } else {
        const rawScore = (scoreInputs[uid] ?? "").trim();
        if (rawScore !== "") {
          payloadGrades.push({
            student_user_id: uid,
            score: Number(rawScore.replace(",", ".")),
            question_scores_json: {},
            feedback: feedbackInputs[uid]?.trim() || null,
          });
        }
      }
    }

    if (payloadGrades.length === 0) {
      setErrorMessage("Preencha ao menos uma nota para salvar.");
      return;
    }

    setFeedback(null);
    setErrorMessage(null);
    setSavingGrades(true);
    try {
      const updated = await upsertAssessmentGrades(
        assessment.id,
        payloadGrades,
      );
      setGradebook(updated);
      populateEditorForAssessment(updated, assessment.id);
      setFeedback(`Notas de "${assessment.title}" salvas.`);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível salvar as notas.",
      );
    } finally {
      setSavingGrades(false);
    }
  }

  const editingAssessment =
    gradebook?.assessments.find((a) => a.id === editingAssessmentId) ?? null;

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

      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
        <label
          htmlFor="grades-course-select"
          className="block text-sm font-semibold text-secondary/80"
        >
          Selecionar turma
        </label>
        <select
          id="grades-course-select"
          value={selectedCourseId}
          onChange={(event) => handleCourseChange(event.target.value)}
          className="mt-1.5 w-full max-w-md rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm font-semibold text-secondary focus:border-secondary"
        >
          {courses.map((course) => (
            <option key={course.id} value={course.id}>
              {course.name} ({course.assessments_count} avaliação(ões))
            </option>
          ))}
        </select>
      </section>

      {gradebook && (
        <>
          <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
            <h2 className="font-display text-xl font-semibold text-text">
              Mapa geral de notas ({gradebook.course.name})
            </h2>

            {gradebook.students.length === 0 ? (
              <p className="mt-3 text-sm text-text/75">
                Ainda não há estudantes matriculados nesta turma.
              </p>
            ) : (
              <div
                className="mt-4 overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Tabela de notas por estudante"
              >
                <table className="tabela-cartoes w-full border-collapse text-left text-sm sm:min-w-[680px]">
                  <thead>
                    <tr className="border-b border-secondary/15 text-secondary/75">
                      <th className="py-2.5 pr-4">Estudante</th>
                      <th className="py-2.5 pr-4">Média</th>
                      {gradebook.assessments.map((assess) => (
                        <th key={assess.id} className="py-2.5 pr-4">
                          {assess.title}
                          {assess.activity_id && (
                            <span className="block font-normal">online</span>
                          )}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-secondary/10">
                    {gradebook.students.map((row) => (
                      <tr key={row.student_user_id}>
                        <td
                          data-rotulo="Estudante"
                          className="py-2.5 pr-4 font-semibold text-secondary"
                        >
                          {row.full_name}
                        </td>
                        <td
                          data-rotulo="Média"
                          className="py-2.5 pr-4 font-semibold tabular-nums text-secondary"
                        >
                          {row.weighted_average !== null
                            ? numberText(row.weighted_average)
                            : "—"}
                        </td>
                        {gradebook.assessments.map((assess) => {
                          const g = row.grades[assess.id];
                          return (
                            <td
                              key={assess.id}
                              data-rotulo={assess.title}
                              className="py-2.5 pr-4 tabular-nums"
                            >
                              {g ? numberText(g.score) : "—"}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {gradebook.assessments.length > 0 && (
              <div className="mt-5 flex flex-wrap gap-2 border-t border-secondary/10 pt-4">
                {gradebook.assessments.map((assess) => {
                  const selected = assess.id === editingAssessmentId;
                  return (
                    <div
                      key={assess.id}
                      className="flex items-center gap-1.5 rounded-tr-[1.25rem] border border-secondary/15 bg-surface px-3 py-1.5 text-sm"
                    >
                      <button
                        type="button"
                        onClick={() =>
                          populateEditorForAssessment(gradebook, assess.id)
                        }
                        className={`font-semibold ${
                          selected
                            ? "text-secondary underline underline-offset-4"
                            : "text-secondary hover:text-text"
                        }`}
                      >
                        Editar: {assess.title}
                      </button>
                      {assess.activity_id ? (
                        // O gabarito de uma atividade online segue as regras dela.
                        <Link
                          href={`/painel/atividades/${assess.activity_id}`}
                          className="link-texto ml-1 text-sm"
                        >
                          Abrir atividade
                        </Link>
                      ) : (
                        <button
                          type="button"
                          onClick={() =>
                            handleToggleAnswerKey(
                              assess.id,
                              !assess.answer_key_released,
                            )
                          }
                          className={`ml-1 rounded-tl-[0.6rem] px-2 py-0.5 text-sm font-medium ${
                            assess.answer_key_released
                              ? "bg-computacao/15 text-secondary"
                              : "bg-surface text-secondary/75"
                          }`}
                        >
                          {assess.answer_key_released
                            ? "Gabarito público"
                            : "Gabarito oculto"}
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          {editingAssessment && gradebook.students.length > 0 && (
            <form
              onSubmit={handleSaveGrades}
              className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
            >
              <h3 className="font-display text-xl font-semibold text-text">
                {editingAssessment.title} (máximo{" "}
                {numberText(editingAssessment.max_score)} pts)
              </h3>
              <p className="mt-1 text-sm text-secondary">
                Lançamento · {ASSESSMENT_KIND_LABELS[editingAssessment.kind]}
              </p>
              {editingAssessment.activity_id && (
                <p className="aviso aviso-atencao mt-3">
                  O site preenche esta coluna com o resultado da atividade online. Se
                  você mudar uma nota aqui, ela fica como você deixou, e a atividade
                  não a troca mais.
                </p>
              )}

              <div className="mt-4 space-y-3">
                {gradebook.students.map((student) => {
                  const uid = student.student_user_id;
                  return (
                    <div
                      key={uid}
                      className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4"
                    >
                      <p className="text-sm font-semibold text-secondary">
                        {student.full_name}
                      </p>

                      {editingAssessment.question_count > 0 ? (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {Array.from(
                            { length: editingAssessment.question_count },
                            (_, idx) => `Q${idx + 1}`,
                          ).map((qKey) => (
                            <label key={qKey} className="text-sm">
                              <span className="mr-1 font-medium text-secondary/80">
                                {qKey}
                              </span>
                              <input
                                type="number"
                                step="0.1"
                                min={0}
                                value={questionInputs[uid]?.[qKey] ?? ""}
                                onChange={(event) =>
                                  setQuestionInputs((prev) => ({
                                    ...prev,
                                    [uid]: {
                                      ...(prev[uid] ?? {}),
                                      [qKey]: event.target.value,
                                    },
                                  }))
                                }
                                className="w-20 rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-2 py-1 font-mono text-sm focus:border-secondary"
                              />
                            </label>
                          ))}
                        </div>
                      ) : (
                        <div className="mt-3 flex flex-wrap items-center gap-3">
                          <label className="text-sm font-semibold text-secondary/80">
                            Nota:
                            <input
                              type="number"
                              step="0.01"
                              min={0}
                              max={editingAssessment.max_score}
                              value={scoreInputs[uid] ?? ""}
                              onChange={(event) =>
                                setScoreInputs((prev) => ({
                                  ...prev,
                                  [uid]: event.target.value,
                                }))
                              }
                              className="ml-2 w-24 rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-2.5 py-1.5 font-mono text-sm text-text focus:border-secondary"
                            />
                          </label>
                          <input
                            type="text"
                            value={feedbackInputs[uid] ?? ""}
                            onChange={(event) =>
                              setFeedbackInputs((prev) => ({
                                ...prev,
                                [uid]: event.target.value,
                              }))
                            }
                            placeholder="Feedback opcional ao estudante"
                            className="min-w-[220px] flex-1 rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-1.5 text-sm text-text focus:border-secondary"
                          />
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              <button
                type="submit"
                disabled={savingGrades}
                className="font-display mt-5 rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-medium text-white hover:bg-text disabled:opacity-55 transition-colors"
              >
                {savingGrades
                  ? "Salvando notas..."
                  : `Salvar notas de ${editingAssessment.title}`}
              </button>
            </form>
          )}

          <SheetsSyncPanel
            course={gradebook.course}
            onSynced={() =>
              loadGradebook(selectedCourseId, editingAssessmentId)
            }
          />

          <form
            onSubmit={handleCreateAssessment}
            className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
          >
            <h3 className="font-display text-lg font-semibold text-text">
              Cadastrar nova avaliação em {gradebook.course.name}
            </h3>
            <p className="mt-1 text-sm text-text">
              Para notas que você lança à mão. Se quiser que a turma responda pelo
              site, crie uma{" "}
              <Link
                href={`/painel/atividades?turma=${gradebook.course.id}`}
                className="link-texto"
              >
                atividade online
              </Link>
              .
            </p>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="sm:col-span-2">
                <label
                  htmlFor="new-assess-title"
                  className="block text-sm font-semibold text-secondary/80"
                >
                  Título
                </label>
                <input
                  id="new-assess-title"
                  type="text"
                  required
                  minLength={2}
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="Ex.: Teste 2 / Lista 2"
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                />
              </div>
              <div>
                <label
                  htmlFor="new-assess-kind"
                  className="block text-sm font-semibold text-secondary/80"
                >
                  Formato
                </label>
                <select
                  id="new-assess-kind"
                  value={kind}
                  onChange={(event) =>
                    setKind(event.target.value as AssessmentKind)
                  }
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                >
                  {Object.entries(ASSESSMENT_KIND_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label
                  htmlFor="new-assess-weight"
                  className="block text-sm font-semibold text-secondary/80"
                >
                  Peso
                </label>
                <input
                  id="new-assess-weight"
                  type="number"
                  step="0.5"
                  min={0.5}
                  max={20}
                  value={weight}
                  onChange={(event) => setWeight(Number(event.target.value))}
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                />
              </div>
              <div>
                <label
                  htmlFor="new-assess-max"
                  className="block text-sm font-semibold text-secondary/80"
                >
                  Nota máxima
                </label>
                <input
                  id="new-assess-max"
                  type="number"
                  step="0.5"
                  min={1}
                  max={100}
                  value={maxScore}
                  onChange={(event) => setMaxScore(Number(event.target.value))}
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                />
              </div>
              <div>
                <label
                  htmlFor="new-assess-qcount"
                  className="block text-sm font-semibold text-secondary/80"
                >
                  Nº de questões (0 = nota única)
                </label>
                <input
                  id="new-assess-qcount"
                  type="number"
                  min={0}
                  max={40}
                  value={questionCount}
                  onChange={(event) =>
                    setQuestionCount(Number(event.target.value))
                  }
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                />
              </div>
              <div className="sm:col-span-2">
                <label
                  htmlFor="new-assess-url"
                  className="block text-sm font-semibold text-secondary/80"
                >
                  URL do gabarito (opcional)
                </label>
                <input
                  id="new-assess-url"
                  type="url"
                  value={answerKeyUrl}
                  onChange={(event) => setAnswerKeyUrl(event.target.value)}
                  placeholder="https://github.com/Projeto-Axioma/aulas/..."
                  className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={creatingAssessment}
              className="font-display mt-4 rounded-tl-[0.95rem] bg-secondary px-5 py-2 text-sm font-medium text-white hover:bg-text disabled:opacity-55 transition-colors"
            >
              {creatingAssessment ? "Criando..." : "Criar avaliação"}
            </button>
          </form>
        </>
      )}
    </div>
  );
}
