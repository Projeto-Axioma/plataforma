"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import OnlineExamRunner from "@/components/selection/OnlineExamRunner";
import {
  ApiError,
  createApplication,
  type ApplicationPublic,
  type CourseModality,
  type GradeLevel,
  type SchoolType,
  type SelectionCurrentResponse,
} from "@/lib/api";
import {
  APPLICATION_STATUS_META,
  GRADE_LEVEL_LABELS,
  MODALITY_LABELS,
  SCHOOL_TYPE_LABELS,
  isMinorFromBirthDate,
} from "@/lib/selection-labels";

interface CandidateSelectionViewProps {
  selection: SelectionCurrentResponse;
  application: ApplicationPublic | null;
  onApplicationChange: (app: ApplicationPublic) => void;
  onRefreshApplication: () => void;
}

export default function CandidateSelectionView({
  selection,
  application,
  onApplicationChange,
  onRefreshApplication,
}: CandidateSelectionViewProps) {
  const extensivoCourses = selection.courses.filter(
    (c) => c.modality === "extensivo",
  );

  const [modality, setModality] = useState<CourseModality>("extensivo");
  const [isReturning, setIsReturning] = useState(false);
  const [firstChoiceId, setFirstChoiceId] = useState(
    extensivoCourses[0]?.id ?? "",
  );
  const [secondChoiceId, setSecondChoiceId] = useState(
    extensivoCourses[1]?.id ?? extensivoCourses[0]?.id ?? "",
  );
  const [schoolName, setSchoolName] = useState("");
  const [schoolType, setSchoolType] = useState<SchoolType>("publica");
  const [gradeLevel, setGradeLevel] = useState<GradeLevel>("2_em");
  const [birthDate, setBirthDate] = useState("2008-05-15");
  const [guardianName, setGuardianName] = useState("");
  const [guardianEmail, setGuardianEmail] = useState("");
  const [previousEditionNote, setPreviousEditionNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const isMinor = isMinorFromBirthDate(birthDate);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);

    if (modality === "extensivo" && firstChoiceId === secondChoiceId) {
      setErrorMessage(
        "Nos cursos extensivos, escolha cursos diferentes para 1ª e 2ª opção.",
      );
      return;
    }

    setSubmitting(true);
    try {
      const created = await createApplication({
        modality,
        is_returning_student: isReturning,
        first_choice_course_id: modality === "extensivo" ? firstChoiceId : null,
        second_choice_course_id:
          modality === "extensivo" ? secondChoiceId : null,
        school_name: schoolName,
        school_type: schoolType,
        grade_level: gradeLevel,
        birth_date: birthDate,
        guardian_name: guardianName.trim() || null,
        guardian_email: guardianEmail.trim() || null,
        previous_edition_note: isReturning
          ? previousEditionNote.trim() || null
          : null,
      });
      onApplicationChange(created);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível registrar sua inscrição.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (!application) {
    return (
      <div className="space-y-6">
        <section className="rounded-2xl bg-secondary p-6 text-white shadow-sm sm:p-7">
          <p className="font-mono text-xs uppercase tracking-widest text-alternative">
            Chamada {selection.edition.code} · Vagas previstas
          </p>
          <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-white/15 bg-white/5 p-4">
              <p className="font-mono text-xs text-alternative">Minicursos</p>
              <p className="mt-1 font-display text-2xl font-bold">
                {selection.edition.minicursos_vacancies} vagas
              </p>
            </div>
            <div className="rounded-xl border border-white/15 bg-white/5 p-4">
              <p className="font-mono text-xs text-alternative">
                Cursos Extensivos
              </p>
              <p className="mt-1 font-display text-2xl font-bold">
                {selection.edition.extensivo_vacancies_each} vagas / curso
              </p>
            </div>
            <div className="rounded-xl border border-white/15 bg-white/5 p-4">
              <p className="font-mono text-xs text-alternative">Reingresso</p>
              <p className="mt-1 font-display text-lg font-bold">
                Vagas adicionais para egressos
              </p>
            </div>
          </div>
        </section>

        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-8"
        >
          <h2 className="font-display text-2xl font-bold text-secondary">
            Formulário de inscrição ({selection.edition.code})
          </h2>
          <p className="mt-1 text-sm text-text/75">
            Preencha seus dados escolares e escolha a modalidade desejada.
          </p>

          {!selection.edition.registration_open && (
            <div
              role="status"
              className="mt-4 rounded-xl border border-dados/45 bg-dados/15 px-4 py-3 text-sm font-medium text-secondary"
            >
              As inscrições desta edição estão encerradas no momento.
            </div>
          )}

          {errorMessage && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
            >
              {errorMessage}
            </div>
          )}

          <div className="mt-6 space-y-5">
            <div>
              <span className="block text-xs font-semibold uppercase tracking-wider text-secondary/80">
                Modalidade
              </span>
              <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {(["extensivo", "minicurso"] as CourseModality[]).map((mod) => {
                  const selected = modality === mod;
                  return (
                    <button
                      key={mod}
                      type="button"
                      onClick={() => setModality(mod)}
                      className={`rounded-xl border p-4 text-left transition-colors ${
                        selected
                          ? "border-primary bg-primary/12 text-secondary"
                          : "border-secondary/15 bg-background text-text/80 hover:border-primary/60"
                      }`}
                    >
                      <span className="block font-display text-base font-bold text-secondary">
                        {MODALITY_LABELS[mod]}
                      </span>
                      <span className="mt-1 block text-xs text-text/75">
                        {mod === "extensivo"
                          ? "Escolha 1ª e 2ª opção entre Álgebra, Análise e Cálculo com Probabilidade."
                          : "25 vagas para sábados temáticos com testes por questão."}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            {modality === "extensivo" && (
              <div className="grid grid-cols-1 gap-4 rounded-xl border border-secondary/15 bg-background p-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="first-choice"
                    className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                  >
                    1ª opção de curso extensivo
                  </label>
                  <select
                    id="first-choice"
                    value={firstChoiceId}
                    onChange={(event) => setFirstChoiceId(event.target.value)}
                    className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-surface px-3 py-2.5 text-sm text-text"
                  >
                    {extensivoCourses.map((course) => (
                      <option key={course.id} value={course.id}>
                        {course.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="second-choice"
                    className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                  >
                    2ª opção de curso extensivo
                  </label>
                  <select
                    id="second-choice"
                    value={secondChoiceId}
                    onChange={(event) => setSecondChoiceId(event.target.value)}
                    className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-surface px-3 py-2.5 text-sm text-text"
                  >
                    {extensivoCourses.map((course) => (
                      <option key={course.id} value={course.id}>
                        {course.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            <div className="rounded-xl border border-secondary/15 bg-background p-4">
              <label className="flex cursor-pointer items-start gap-3">
                <input
                  type="checkbox"
                  checked={isReturning}
                  onChange={(event) => setIsReturning(event.target.checked)}
                  className="mt-1 h-4 w-4 accent-primary"
                />
                <span className="text-sm text-secondary">
                  <strong className="block">
                    Solicitar reingresso (egresso do Projeto Axioma)
                  </strong>
                  <span className="text-xs text-text/75">
                    Ex-alunos participantes concorrem a vagas adicionais sem
                    realizar a prova objetiva on-line.
                  </span>
                </span>
              </label>

              {isReturning && (
                <div className="mt-3">
                  <label
                    htmlFor="previous-edition-note"
                    className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                  >
                    Edição e turma cursadas anteriormente
                  </label>
                  <input
                    id="previous-edition-note"
                    type="text"
                    maxLength={240}
                    value={previousEditionNote}
                    onChange={(event) =>
                      setPreviousEditionNote(event.target.value)
                    }
                    placeholder="Ex.: Ciclo 2026.2 — Álgebra"
                    className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-surface px-3.5 py-2 text-sm text-text"
                  />
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label
                  htmlFor="school-name"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  Nome da escola atual
                </label>
                <input
                  id="school-name"
                  type="text"
                  required
                  minLength={2}
                  maxLength={180}
                  value={schoolName}
                  onChange={(event) => setSchoolName(event.target.value)}
                  placeholder="Ex.: Colégio Estadual / CAp / Instituto Federal"
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text"
                />
              </div>

              <div>
                <label
                  htmlFor="school-type"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  Rede de ensino
                </label>
                <select
                  id="school-type"
                  value={schoolType}
                  onChange={(event) =>
                    setSchoolType(event.target.value as SchoolType)
                  }
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3 py-2.5 text-sm text-text"
                >
                  {(["publica", "privada"] as SchoolType[]).map((type) => (
                    <option key={type} value={type}>
                      {SCHOOL_TYPE_LABELS[type]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="grade-level"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  Série atual
                </label>
                <select
                  id="grade-level"
                  value={gradeLevel}
                  onChange={(event) =>
                    setGradeLevel(event.target.value as GradeLevel)
                  }
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3 py-2.5 text-sm text-text"
                >
                  {(["9_ef", "1_em", "2_em", "3_em"] as GradeLevel[]).map(
                    (grade) => (
                      <option key={grade} value={grade}>
                        {GRADE_LEVEL_LABELS[grade]}
                      </option>
                    ),
                  )}
                </select>
              </div>

              <div>
                <label
                  htmlFor="birth-date"
                  className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                >
                  Data de nascimento
                </label>
                <input
                  id="birth-date"
                  type="date"
                  required
                  value={birthDate}
                  onChange={(event) => setBirthDate(event.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-background px-3.5 py-2.5 text-sm text-text"
                />
              </div>
            </div>

            {isMinor && (
              <div className="grid grid-cols-1 gap-4 rounded-xl border border-dados/45 bg-dados/12 p-4 sm:grid-cols-2">
                <p className="text-xs font-medium text-secondary sm:col-span-2">
                  Como você é menor de 18 anos, informe os dados do responsável
                  legal (também exigido no termo de autorização):
                </p>
                <div>
                  <label
                    htmlFor="guardian-name"
                    className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                  >
                    Nome do responsável legal
                  </label>
                  <input
                    id="guardian-name"
                    type="text"
                    required
                    minLength={2}
                    maxLength={180}
                    value={guardianName}
                    onChange={(event) => setGuardianName(event.target.value)}
                    placeholder="Nome completo"
                    className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-surface px-3.5 py-2 text-sm text-text"
                  />
                </div>
                <div>
                  <label
                    htmlFor="guardian-email"
                    className="block text-xs font-semibold uppercase tracking-wider text-secondary/80"
                  >
                    E-mail do responsável
                  </label>
                  <input
                    id="guardian-email"
                    type="email"
                    required
                    value={guardianEmail}
                    onChange={(event) => setGuardianEmail(event.target.value)}
                    placeholder="responsavel@exemplo.org"
                    className="mt-1.5 w-full rounded-lg border border-secondary/20 bg-surface px-3.5 py-2 text-sm text-text"
                  />
                </div>
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={submitting || !selection.edition.registration_open}
            className="mt-6 rounded-lg bg-secondary px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-primary disabled:cursor-not-allowed disabled:opacity-55"
          >
            {submitting
              ? "Registrando inscrição..."
              : `Enviar inscrição na Chamada ${selection.edition.code}`}
          </button>
        </form>
      </div>
    );
  }

  const statusMeta = APPLICATION_STATUS_META[application.status];
  const canAccessEnrollment =
    application.status === "convocado" || application.status === "matriculado";

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-5">
          <div>
            <p className="font-mono text-xs uppercase tracking-widest text-primary">
              Sua inscrição · Chamada {selection.edition.code}
            </p>
            <h2 className="mt-1 font-display text-2xl font-bold text-secondary">
              {MODALITY_LABELS[application.modality]}
              {application.is_returning_student ? " · Reingresso" : ""}
            </h2>
          </div>

          <span
            className={`inline-flex rounded-full border px-3.5 py-1 font-mono text-xs font-semibold ${statusMeta.badgeClass}`}
          >
            {statusMeta.label}
          </span>
        </div>

        <dl className="mt-5 grid grid-cols-1 gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="font-mono text-xs uppercase text-secondary/70">
              1ª opção
            </dt>
            <dd className="mt-1 font-semibold text-secondary">
              {application.first_choice_name ?? "Minicursos"}
            </dd>
          </div>

          {application.modality === "extensivo" && (
            <div>
              <dt className="font-mono text-xs uppercase text-secondary/70">
                2ª opção
              </dt>
              <dd className="mt-1 font-semibold text-secondary">
                {application.second_choice_name ?? "—"}
              </dd>
            </div>
          )}

          <div>
            <dt className="font-mono text-xs uppercase text-secondary/70">
              Turma atribuída
            </dt>
            <dd className="mt-1 font-semibold text-secondary">
              {application.assigned_course_name ?? "Aguardando resultado"}
            </dd>
          </div>

          <div>
            <dt className="font-mono text-xs uppercase text-secondary/70">
              {application.is_returning_student
                ? "Fluxo"
                : "Nota / Classificação"}
            </dt>
            <dd className="mt-1 font-semibold text-secondary">
              {application.is_returning_student
                ? "Reingresso (dispensa prova)"
                : application.exam_score !== null
                  ? `${application.exam_score.toFixed(1)} pts${
                      application.ranking_position
                        ? ` · ${application.ranking_position}º lugar`
                        : ""
                    }`
                  : "Prova pendente"}
            </dd>
          </div>
        </dl>

        {canAccessEnrollment && (
          <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-computacao/40 bg-computacao/12 p-4">
            <div>
              <p className="font-display text-sm font-bold text-secondary">
                {application.status === "matriculado"
                  ? "Matrícula confirmada!"
                  : "Você foi convocado(a)!"}
              </p>
              <p className="mt-0.5 text-xs text-text/80">
                Acesse a aba de Matrícula para acompanhar ou enviar os 3
                documentos obrigatórios.
              </p>
            </div>
            <Link
              href="/painel/matricula"
              className="rounded-lg bg-secondary px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-primary"
            >
              Ir para Matrícula e Documentos →
            </Link>
          </div>
        )}
      </section>

      {!application.is_returning_student ? (
        <OnlineExamRunner
          edition={selection.edition}
          publishedQuestionsCount={selection.published_questions_count}
          totalExamPoints={selection.total_exam_points}
          onAttemptSubmitted={onRefreshApplication}
        />
      ) : (
        <section className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm">
          <p className="font-mono text-xs uppercase tracking-widest text-primary">
            Fluxo de Reingresso
          </p>
          <p className="mt-2 text-sm leading-relaxed text-text/85">
            Como egresso(a) do Projeto Axioma, sua solicitação será avaliada pela
            equipe em vagas adicionais após conferência do histórico anterior
            {application.previous_edition_note
              ? ` (${application.previous_edition_note})`
              : ""}
            .
          </p>
        </section>
      )}
    </div>
  );
}
