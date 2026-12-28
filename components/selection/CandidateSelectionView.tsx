"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import ApplicationForm from "@/components/selection/ApplicationForm";
import OnlineExamRunner from "@/components/selection/OnlineExamRunner";
import {
  getMyExamAttempt,
  type ApplicationPublic,
  type ExamAttemptStateResponse,
  type SelectionCurrentResponse,
} from "@/lib/api";
import {
  APPLICATION_STATUS_META,
  MODALITY_LABELS,
  examRequirementLabel,
} from "@/lib/selection-labels";

function formatExamWindowDate(iso: string): string {
  return new Date(iso).toLocaleString("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

interface CandidateSelectionViewProps {
  selection: SelectionCurrentResponse;
  accountEmail: string;
  application: ApplicationPublic | null;
  onApplicationChange: (app: ApplicationPublic) => void;
  onRefreshApplication: () => void;
}

export default function CandidateSelectionView({
  selection,
  accountEmail,
  application,
  onApplicationChange,
  onRefreshApplication,
}: CandidateSelectionViewProps) {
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

        <ApplicationForm
          selection={selection}
          accountEmail={accountEmail}
          onCreated={onApplicationChange}
        />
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
