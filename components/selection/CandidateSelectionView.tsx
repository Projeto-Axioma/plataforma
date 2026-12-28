"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import OnlineExamRunner from "@/components/selection/OnlineExamRunner";
import { EDITION_CONFIG } from "@/config/edition";
import {
  ApiError,
  createApplication,
  getMyExamAttempt,
  type ApplicationPublic,
  type CourseModality,
  type ExamAttemptStateResponse,
  type GradeLevel,
  type SchoolType,
  type SelectionCurrentResponse,
} from "@/lib/api";
import { closedRegistrationNotice } from "@/lib/edition-badge";
import {
  APPLICATION_STATUS_META,
  GRADE_LEVEL_LABELS,
  MIN_APPLICANT_AGE,
  MODALITY_LABELS,
  REGULATION_TITLE,
  SCHOOL_TYPE_LABELS,
  examRequirementLabel,
  isMinorFromBirthDate,
} from "@/lib/selection-labels";

function formatExamWindowDate(iso: string): string {
  return new Date(iso).toLocaleString("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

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
  const [wantsBoth, setWantsBoth] = useState(false);
  const [acceptsRegulation, setAcceptsRegulation] = useState(false);
  const [guardianConsent, setGuardianConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const isMinor = isMinorFromBirthDate(birthDate);

  const resultsPublished = selection.edition.results_published;
  // Seção 3.3: a modalidade pode ter sido dispensada da prova ao fim das inscrições.
  const modalityExamRequired = application
    ? application.modality === "minicurso"
      ? selection.edition.minicurso_exam_required
      : selection.edition.extensivo_exam_required
    : null;
  const takesExam =
    Boolean(application) &&
    !application?.is_returning_student &&
    modalityExamRequired !== false;
  const [examState, setExamState] = useState<ExamAttemptStateResponse | null>(
    null,
  );
  const [examStateReady, setExamStateReady] = useState(false);

  // Enquanto o resultado não é publicado, a API não devolve a nota. Para a tela da
  // prova não mostrar "0,0" depois do envio, esta tela confere se a prova já foi
  // enviada e, nesse caso, mostra o comprovante de envio no lugar dela. A tela da
  // prova só monta depois dessa conferência (ou da falha dela), senão ela exibiria
  // "0,0" até a resposta chegar.
  const refreshExamState = useCallback(() => {
    if (!takesExam) return;
    getMyExamAttempt()
      .then(setExamState)
      .catch(() => undefined)
      .finally(() => setExamStateReady(true));
  }, [takesExam]);

  useEffect(() => {
    refreshExamState();
  }, [refreshExamState]);

  const handleAttemptSubmitted = useCallback(() => {
    // Tira a tela da prova do ar enquanto o estado novo não chega: ela mostraria "0,0".
    setExamStateReady(false);
    refreshExamState();
    onRefreshApplication();
  }, [onRefreshApplication, refreshExamState]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);

    if (modality === "extensivo" && firstChoiceId === secondChoiceId) {
      setErrorMessage(
        "Nos cursos longos, escolha cursos diferentes para 1ª e 2ª opção.",
      );
      return;
    }
    if (!acceptsRegulation) {
      setErrorMessage(
        "Para se inscrever, declare que leu e concorda com o Regulamento e a Chamada.",
      );
      return;
    }
    if (isMinor && !guardianConsent) {
      setErrorMessage(
        "Para menores de 18 anos, declare que o responsável legal está ciente e de acordo com a inscrição.",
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
        wants_both_courses: modality === "extensivo" && wantsBoth,
        school_name: schoolName,
        school_type: schoolType,
        grade_level: gradeLevel,
        birth_date: birthDate,
        guardian_name: guardianName.trim() || null,
        guardian_email: guardianEmail.trim() || null,
        previous_edition_note: isReturning
          ? previousEditionNote.trim() || null
          : null,
        accepts_regulation: acceptsRegulation,
        guardian_consent: isMinor && guardianConsent,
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
        <section className="rounded-tr-[2rem] bg-secondary p-6 text-white sm:p-7">
          <p className="text-sm text-alternative">
            Chamada {selection.edition.code} · Vagas previstas
          </p>
          <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-tr-[1.25rem] border border-white/15 bg-white/5 p-4">
              <p className="text-sm text-alternative">Minicursos</p>
              <p className="mt-1 font-display text-2xl font-semibold">
                {selection.edition.minicursos_vacancies} vagas
              </p>
            </div>
            <div className="rounded-tr-[1.25rem] border border-white/15 bg-white/5 p-4">
              <p className="text-sm text-alternative">
                Cursos Longos
              </p>
              <p className="mt-1 font-display text-2xl font-semibold">
                {selection.edition.extensivo_vacancies_each} vagas / curso
              </p>
            </div>
            <div className="rounded-tr-[1.25rem] border border-white/15 bg-white/5 p-4">
              <p className="text-sm text-alternative">Reingresso</p>
              <p className="mt-1 font-display text-lg font-semibold">
                Vagas adicionais para egressos
              </p>
            </div>
          </div>
        </section>

        <form
          onSubmit={handleSubmit}
          className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8"
        >
          <h2 className="font-display text-2xl font-semibold text-text">
            Formulário de inscrição ({selection.edition.code})
          </h2>
          <p className="mt-1 text-sm text-text">
            Preencha seus dados escolares e escolha a modalidade desejada.
          </p>

          {!selection.edition.registration_open && (
            <div
              role="status"
              className="mt-4 rounded-tr-[1.25rem] border border-dados/45 bg-dados/15 px-4 py-3 text-sm font-medium text-secondary"
            >
              {closedRegistrationNotice(selection.edition, EDITION_CONFIG)}
            </div>
          )}

          {errorMessage && (
            <div
              role="alert"
              className="mt-4 rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
            >
              {errorMessage}
            </div>
          )}

          <div className="mt-6 space-y-5">
            <div>
              <span className="block text-sm font-semibold text-secondary">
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
                      className={`font-display rounded-tr-[1.25rem] border p-4 text-left transition-colors ${
                        selected
                          ? "border-primary bg-primary/12 text-secondary"
                          : "border-secondary/15 bg-surface text-text hover:border-secondary"
                      }`}
                    >
                      <span className="block font-display text-base font-semibold text-secondary">
                        {MODALITY_LABELS[mod]}
                      </span>
                      <span className="mt-1 block text-sm text-text">
                        {mod === "extensivo"
                          ? "Escolha a 1ª e a 2ª opção entre os três cursos longos: Álgebra; Análise; Probabilidade e Cálculo."
                          : `${selection.edition.minicursos_vacancies} vagas para sábados com tópicos diversos e independentes.`}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            {modality === "extensivo" && (
              <div className="grid grid-cols-1 gap-4 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="first-choice"
                    className="block text-sm font-semibold text-secondary"
                  >
                    1ª opção de curso longo
                  </label>
                  <select
                    id="first-choice"
                    value={firstChoiceId}
                    onChange={(event) => setFirstChoiceId(event.target.value)}
                    className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm text-text focus:border-secondary"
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
                    className="block text-sm font-semibold text-secondary"
                  >
                    2ª opção de curso longo
                  </label>
                  <select
                    id="second-choice"
                    value={secondChoiceId}
                    onChange={(event) => setSecondChoiceId(event.target.value)}
                    className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm text-text focus:border-secondary"
                  >
                    {extensivoCourses.map((course) => (
                      <option key={course.id} value={course.id}>
                        {course.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="flex cursor-pointer items-start gap-3">
                    <input
                      type="checkbox"
                      checked={wantsBoth}
                      onChange={(event) => setWantsBoth(event.target.checked)}
                      className="mt-1 h-4 w-4 accent-primary"
                    />
                    <span className="text-sm text-secondary">
                      <strong className="block">
                        Quero cursar a 1ª e a 2ª opção simultaneamente
                      </strong>
                      <span className="text-sm text-text">
                        Se, na sua vez, os dois cursos tiverem vaga, você fica
                        com uma vaga em cada um; se não, vale a regra de um
                        curso só.
                      </span>
                    </span>
                  </label>
                  {wantsBoth && (
                    <p className="aviso aviso-atencao mt-3">
                      A matrícula em dois cursos longos depende da
                      compatibilidade de horários, que será definida no
                      calendário dos cursos longos. Não há garantia de que essa
                      possibilidade exista neste período.
                    </p>
                  )}
                </div>
              </div>
            )}

            <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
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
                  <span className="text-sm text-text">
                    Para quem já esteve matriculado em qualquer edição anterior
                    (inclusive o ciclo piloto): não faz a prova online, ocupa
                    vaga à parte e pode escolher qualquer curso, inclusive dois
                    cursos longos, se houver compatibilidade de horários.
                  </span>
                </span>
              </label>

              {isReturning && (
                <div className="mt-3">
                  <label
                    htmlFor="previous-edition-note"
                    className="block text-sm font-semibold text-secondary"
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
                    className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2 text-sm text-text focus:border-secondary"
                  />
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label
                  htmlFor="school-name"
                  className="block text-sm font-semibold text-secondary"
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
                  className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2.5 text-sm text-text focus:border-secondary"
                />
              </div>

              <div>
                <label
                  htmlFor="school-type"
                  className="block text-sm font-semibold text-secondary"
                >
                  Rede de ensino
                </label>
                <select
                  id="school-type"
                  value={schoolType}
                  onChange={(event) =>
                    setSchoolType(event.target.value as SchoolType)
                  }
                  className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm text-text focus:border-secondary"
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
                  className="block text-sm font-semibold text-secondary"
                >
                  Série atual
                </label>
                <select
                  id="grade-level"
                  value={gradeLevel}
                  onChange={(event) =>
                    setGradeLevel(event.target.value as GradeLevel)
                  }
                  className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm text-text focus:border-secondary"
                >
                  {(["8_ef", "9_ef", "1_em", "2_em", "3_em"] as GradeLevel[]).map(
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
                  className="block text-sm font-semibold text-secondary"
                >
                  Data de nascimento
                </label>
                <input
                  id="birth-date"
                  type="date"
                  required
                  value={birthDate}
                  onChange={(event) => setBirthDate(event.target.value)}
                  aria-describedby="birth-date-hint"
                  className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2.5 text-sm text-text focus:border-secondary"
                />
                <p id="birth-date-hint" className="mt-1 text-sm text-text">
                  Idade mínima de {MIN_APPLICANT_AGE} anos na data da inscrição.
                </p>
              </div>
            </div>

            {isMinor && (
              <div className="grid grid-cols-1 gap-4 rounded-tr-[1.25rem] border border-dados/45 bg-dados/12 p-4 sm:grid-cols-2">
                <p className="text-sm font-medium text-secondary sm:col-span-2">
                  Como você é menor de 18 anos, informe os dados do responsável
                  legal (também exigido no termo de autorização):
                </p>
                <div>
                  <label
                    htmlFor="guardian-name"
                    className="block text-sm font-semibold text-secondary"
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
                    className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2 text-sm text-text focus:border-secondary"
                  />
                </div>
                <div>
                  <label
                    htmlFor="guardian-email"
                    className="block text-sm font-semibold text-secondary"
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
                    className="mt-1.5 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3.5 py-2 text-sm text-text focus:border-secondary"
                  />
                </div>
              </div>
            )}

            <fieldset className="cartao-item space-y-3 p-4">
              <legend className="rotulo-campo px-1">Declarações</legend>
              <p className="text-sm text-text">
                Leia o <strong>{REGULATION_TITLE}</strong> e a Chamada desta
                edição antes de enviar. Seus dados são tratados conforme a{" "}
                <Link href="/privacidade" className="font-medium underline">
                  política de privacidade
                </Link>
                .
              </p>
              <label className="flex cursor-pointer items-start gap-3">
                <input
                  type="checkbox"
                  required
                  checked={acceptsRegulation}
                  onChange={(event) =>
                    setAcceptsRegulation(event.target.checked)
                  }
                  className="mt-1 h-4 w-4 accent-primary"
                />
                <span className="text-sm font-medium text-secondary">
                  Li e concordo com o Regulamento e a Chamada.
                </span>
              </label>
              {isMinor && (
                <label className="flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    required
                    checked={guardianConsent}
                    onChange={(event) =>
                      setGuardianConsent(event.target.checked)
                    }
                    className="mt-1 h-4 w-4 accent-primary"
                  />
                  <span className="text-sm font-medium text-secondary">
                    Declaro que meu responsável legal leu o Regulamento e a
                    Chamada, está ciente desta inscrição e concorda com ela.
                  </span>
                </label>
              )}
              <p className="text-sm text-text">
                A data e a hora de cada declaração ficam registradas com a
                inscrição.
              </p>
            </fieldset>
          </div>

          <button
            type="submit"
            disabled={submitting || !selection.edition.registration_open}
            className="mt-6 rounded-tl-[0.95rem] bg-secondary px-6 py-3 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-55"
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
  const finishedAttempt =
    examState?.attempt && examState.attempt.status !== "em_andamento"
      ? examState.attempt
      : null;
  const showSubmittedReceipt = Boolean(finishedAttempt) && !resultsPublished;
  const examStartsAt = selection.edition.exam_starts_at;
  const examEndsAt = selection.edition.exam_ends_at;

  return (
    <div className="space-y-6">
      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-5">
          <div>
            <h2 className="font-display text-2xl font-semibold text-text">
              {MODALITY_LABELS[application.modality]}
              {application.is_returning_student ? " · Reingresso" : ""}
            </h2>
            <p className="mt-1 text-sm text-secondary">
              Sua inscrição, Chamada {selection.edition.code}
            </p>
          </div>

          <span
            className={`inline-flex rounded-tl-[0.6rem] border px-3.5 py-1 text-sm font-medium ${statusMeta.badgeClass}`}
          >
            {statusMeta.label}
          </span>
        </div>

        <dl className="mt-5 grid grid-cols-1 gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-sm text-secondary">
              1ª opção
            </dt>
            <dd className="mt-1 font-semibold text-secondary">
              {application.first_choice_name ?? "Minicursos"}
            </dd>
          </div>

          {application.modality === "extensivo" && (
            <div>
              <dt className="text-sm text-secondary">
                2ª opção
              </dt>
              <dd className="mt-1 font-semibold text-secondary">
                {application.second_choice_name ?? "—"}
              </dd>
            </div>
          )}

          <div>
            <dt className="text-sm text-secondary">
              Turma atribuída
            </dt>
            <dd className="mt-1 font-semibold text-secondary">
              {application.assigned_course_name
                ? `${application.assigned_course_name}${
                    application.assigned_second_course_name
                      ? ` + ${application.assigned_second_course_name}`
                      : ""
                  }`
                : "Aguardando resultado"}
            </dd>
            {application.wants_both_courses && (
              <dd className="mt-1 text-sm text-text">
                Pediu para cursar as duas opções (depende da compatibilidade de
                horários).
              </dd>
            )}
          </div>

          <div>
            <dt className="text-sm text-secondary">
              {application.is_returning_student
                ? "Fluxo"
                : "Nota / Classificação"}
            </dt>
            <dd className="mt-1 font-semibold text-secondary">
              {application.is_returning_student
                ? "Reingresso (dispensa prova)"
                : modalityExamRequired === false
                  ? "Sem prova nesta modalidade"
                  : application.exam_score !== null
                  ? `${application.exam_score.toFixed(1)} pts${
                      application.ranking_position
                        ? ` · ${application.ranking_position}º lugar`
                        : ""
                    }`
                  : resultsPublished
                    ? "Prova pendente"
                    : "Divulgada com o resultado"}
            </dd>
          </div>
        </dl>

        {canAccessEnrollment && (
          <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-tr-[1.25rem] border border-computacao/40 bg-computacao/12 p-4">
            <div>
              <p className="font-display text-sm font-semibold text-secondary">
                {application.status === "matriculado"
                  ? "Matrícula confirmada!"
                  : "Você foi convocado(a)!"}
              </p>
              <p className="mt-0.5 text-sm text-text">
                Acesse a aba de Matrícula para acompanhar ou enviar os 3
                documentos obrigatórios.
              </p>
            </div>
            <Link
              href="/painel/matricula"
              className="rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white transition-colors hover:bg-text"
            >
              Ir para Matrícula e Documentos
            </Link>
          </div>
        )}
      </section>

      {!application.is_returning_student && (
        <p className="aviso aviso-atencao">
          Prova online de {MODALITY_LABELS[application.modality]}:{" "}
          {examRequirementLabel(modalityExamRequired)}.
        </p>
      )}

      {takesExam &&
        (examStartsAt || examEndsAt) &&
        !finishedAttempt && (
          <p className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface px-4 py-3 text-sm text-secondary">
            Janela da prova online:{" "}
            {examStartsAt
              ? `a partir de ${formatExamWindowDate(examStartsAt)}`
              : "já disponível"}
            {examEndsAt
              ? ` até ${formatExamWindowDate(examEndsAt)}. A prova é encerrada nesse horário, mesmo que o seu tempo não tenha acabado.`
              : "."}
          </p>
        )}

      {!application.is_returning_student && modalityExamRequired === false ? (
        <section className="cartao p-6">
          <p className="text-sm font-medium text-computacao">
            Sem prova online
          </p>
          <p className="mt-2 text-sm leading-relaxed text-text">
            Ao fim das inscrições, os inscritos de{" "}
            {MODALITY_LABELS[application.modality]} couberam nas vagas: não
            haverá prova nesta modalidade e a convocação é direta. Acompanhe o
            resultado nesta página e no seu e-mail.
          </p>
        </section>
      ) : !application.is_returning_student && showSubmittedReceipt && finishedAttempt ? (
        <section className="rounded-tr-[2rem] border border-computacao/35 bg-background p-6 sm:p-8">
          <p className="text-sm font-medium text-computacao">Prova enviada</p>
          <h2 className="mt-2 font-display text-2xl font-semibold text-text">
            Respostas registradas na Chamada {selection.edition.code}
          </h2>
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
              <p className="text-sm text-secondary">Questões respondidas</p>
              <p className="mt-1 font-display text-2xl font-semibold text-text">
                {examState?.answers.length ?? 0} de{" "}
                {examState?.questions.length ?? 0}
              </p>
            </div>
            <div className="rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4">
              <p className="text-sm text-secondary">Envio registrado em</p>
              <p className="mt-1 text-sm font-semibold text-secondary">
                {finishedAttempt.submitted_at
                  ? new Date(finishedAttempt.submitted_at).toLocaleString(
                      "pt-BR",
                    )
                  : "Automático"}
              </p>
            </div>
          </div>
          <p className="mt-4 text-sm text-text">
            Sua nota e sua classificação aparecem aqui quando a coordenação
            publicar o resultado da seleção.
          </p>
        </section>
      ) : !application.is_returning_student && !examStateReady ? (
        <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
          <p className="text-sm text-secondary">
            Carregando ambiente da prova online...
          </p>
        </section>
      ) : !application.is_returning_student ? (
        <OnlineExamRunner
          edition={selection.edition}
          publishedQuestionsCount={selection.published_questions_count}
          totalExamPoints={selection.total_exam_points}
          onAttemptSubmitted={handleAttemptSubmitted}
        />
      ) : (
        <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
          <p className="text-sm text-secondary">
            Fluxo de Reingresso
          </p>
          <p className="mt-2 text-sm leading-relaxed text-text">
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
