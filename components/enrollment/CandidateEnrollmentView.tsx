"use client";

import Link from "next/link";
import { useState } from "react";
import {
  ApiError,
  getEnrollmentDocumentDownloadUrl,
  uploadEnrollmentDocument,
  type EnrollmentDocType,
  type EnrollmentMeResponse,
} from "@/lib/api";
import {
  APPLICATION_STATUS_META,
  DOC_REVIEW_STATUS_META,
  DOC_TYPE_META,
} from "@/lib/selection-labels";

interface CandidateEnrollmentViewProps {
  enrollment: EnrollmentMeResponse;
  onRefresh: () => void;
}

export default function CandidateEnrollmentView({
  enrollment,
  onRefresh,
}: CandidateEnrollmentViewProps) {
  const [selectedFiles, setSelectedFiles] = useState<
    Partial<Record<EnrollmentDocType, File | null>>
  >({});
  const [uploadResetKeys, setUploadResetKeys] = useState<
    Record<EnrollmentDocType, number>
  >({
    identidade: 0,
    comprovante_escolar: 0,
    termo_aceite: 0,
  });
  const [uploadingType, setUploadingType] = useState<EnrollmentDocType | null>(
    null,
  );
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const app = enrollment.application;

  if (!app) {
    return (
      <section className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-8">
        <h2 className="font-display text-2xl font-bold text-secondary">
          Nenhuma inscrição registrada nesta edição
        </h2>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-text/80">
          Para enviar documentos de matrícula, inscreva-se primeiro no processo
          seletivo da Chamada 2027.1.
        </p>
        <Link
          href="/painel/selecao"
          className="mt-5 inline-flex rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary"
        >
          Ir para Processo Seletivo →
        </Link>
      </section>
    );
  }

  const canUploadDocs =
    app.status === "convocado" || app.status === "matriculado";
  const appStatusMeta = APPLICATION_STATUS_META[app.status];

  if (!canUploadDocs) {
    return (
      <section className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-mono text-xs uppercase tracking-widest text-primary">
              Situação atual na seleção
            </p>
            <h2 className="mt-1 font-display text-2xl font-bold text-secondary">
              Envio de documentos aguardando convocação
            </h2>
          </div>
          <span
            className={`inline-flex rounded-full border px-3.5 py-1 font-mono text-xs font-semibold ${appStatusMeta.badgeClass}`}
          >
            {appStatusMeta.label}
          </span>
        </div>
        <p className="mt-3 text-sm leading-relaxed text-text/80">
          Assim que sua inscrição for marcada como{" "}
          <strong>Convocado</strong> pela equipe do Axioma, esta página
          desbloqueará o envio da identidade, comprovante escolar e termo
          assinado.
        </p>
        <Link
          href="/painel/selecao"
          className="mt-5 inline-flex rounded-lg bg-secondary px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary"
        >
          Acompanhar Processo Seletivo →
        </Link>
      </section>
    );
  }

  const docsByType = new Map(
    enrollment.documents.map((doc) => [doc.doc_type, doc]),
  );

  async function handleUpload(docType: EnrollmentDocType) {
    const file = selectedFiles[docType];
    if (!file) {
      setErrorMessage("Selecione um arquivo PDF, PNG ou JPEG antes de enviar.");
      return;
    }

    setFeedback(null);
    setErrorMessage(null);
    setUploadingType(docType);
    try {
      await uploadEnrollmentDocument(docType, file);
      setSelectedFiles((prev) => ({ ...prev, [docType]: null }));
      setUploadResetKeys((prev) => ({ ...prev, [docType]: prev[docType] + 1 }));
      setFeedback(
        `Documento "${DOC_TYPE_META[docType].title}" enviado com sucesso para conferência.`,
      );
      onRefresh();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível enviar o documento.",
      );
    } finally {
      setUploadingType(null);
    }
  }

  return (
    <div className="space-y-6">
      <section
        className={`rounded-2xl p-6 shadow-sm sm:p-7 ${
          app.status === "matriculado"
            ? "bg-computacao text-white"
            : "bg-secondary text-white"
        }`}
      >
        <p className="font-mono text-xs uppercase tracking-widest text-alternative">
          {app.status === "matriculado"
            ? "Matrícula confirmada · Acesso de Aluno liberado"
            : "Convocação ativa · Etapa documental"}
        </p>
        <h2 className="mt-1 font-display text-2xl font-bold text-white">
          Turma atribuída: {app.assigned_course_name ?? "A definir"}
        </h2>
        <p className="mt-2 max-w-2xl text-sm text-white/90">
          {app.status === "matriculado"
            ? "Todos os seus documentos obrigatórios foram validados e sua conta já possui acesso às áreas de Aluno."
            : "Envie os 3 documentos abaixo em PDF, PNG ou JPEG (máximo 10 MB por arquivo). Após aprovação da equipe, sua conta passa automaticamente para ALUNO."}
        </p>
      </section>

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

      <div className="grid grid-cols-1 gap-5">
        {enrollment.required_doc_types.map((docType) => {
          const meta = DOC_TYPE_META[docType];
          const existing = docsByType.get(docType);
          const statusMeta = existing
            ? DOC_REVIEW_STATUS_META[existing.review_status]
            : null;
          const chosenFile = selectedFiles[docType] ?? null;
          const isBusy = uploadingType === docType;

          return (
            <section
              key={docType}
              className="rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="font-display text-lg font-bold text-secondary">
                    {meta.title}
                  </h3>
                  <p className="mt-1 text-xs text-text/75">{meta.helper}</p>
                </div>

                {statusMeta ? (
                  <span
                    className={`inline-flex rounded-full border px-3 py-0.5 font-mono text-xs font-semibold ${statusMeta.badgeClass}`}
                  >
                    {statusMeta.label}
                  </span>
                ) : (
                  <span className="inline-flex rounded-full border border-secondary/20 bg-background px-3 py-0.5 font-mono text-xs font-semibold text-secondary/75">
                    Não enviado
                  </span>
                )}
              </div>

              {existing && (
                <div className="mt-4 rounded-xl border border-secondary/10 bg-background p-3.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-secondary">
                      Arquivo atual: <strong>{existing.original_filename}</strong>{" "}
                      ({Math.max(1, Math.round(existing.size_bytes / 1024))} KB)
                    </span>
                    <a
                      href={getEnrollmentDocumentDownloadUrl(existing.id)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-semibold text-primary underline decoration-primary/50 underline-offset-4 hover:text-secondary"
                    >
                      Baixar arquivo enviado
                    </a>
                  </div>

                  {existing.review_note && (
                    <p className="mt-2 rounded-lg border border-dados/40 bg-dados/15 px-3 py-2 text-secondary">
                      <strong>Observação da equipe:</strong>{" "}
                      {existing.review_note}
                    </p>
                  )}
                </div>
              )}

              <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-secondary/10 pt-4">
                <input
                  key={uploadResetKeys[docType]}
                  id={`upload-${docType}`}
                  aria-label={`Selecionar arquivo para ${meta.title}`}
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
                  onChange={(event) => {
                    const file = event.target.files?.[0] ?? null;
                    setSelectedFiles((prev) => ({
                      ...prev,
                      [docType]: file,
                    }));
                  }}
                  className="text-xs text-text file:mr-3 file:rounded-lg file:border file:border-secondary/20 file:bg-background file:px-3 file:py-1.5 file:font-semibold file:text-secondary hover:file:border-primary"
                />

                <button
                  type="button"
                  disabled={!chosenFile || isBusy}
                  onClick={() => handleUpload(docType)}
                  className="rounded-lg bg-secondary px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-primary disabled:cursor-not-allowed disabled:opacity-55"
                >
                  {isBusy
                    ? "Enviando..."
                    : existing
                      ? "Substituir arquivo"
                      : "Enviar documento"}
                </button>
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
