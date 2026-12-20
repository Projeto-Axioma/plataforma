"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  confirmEnrollment,
  getEnrollmentDocumentDownloadUrl,
  listAdminEnrollments,
  reviewEnrollmentDocument,
  type AdminEnrollmentItem,
  type EnrollmentDocType,
} from "@/lib/api";
import {
  APPLICATION_STATUS_META,
  DOC_REVIEW_STATUS_META,
  DOC_TYPE_META,
} from "@/lib/selection-labels";
import { ROLE_LABELS } from "@/config/navigation";

const DOC_ORDER: EnrollmentDocType[] = [
  "identidade",
  "comprovante_escolar",
  "termo_aceite",
];

export default function AdminEnrollmentReviewView() {
  const [items, setItems] = useState<AdminEnrollmentItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [noteInputs, setNoteInputs] = useState<Record<string, string>>({});
  const [activeNoteDocId, setActiveNoteDocId] = useState<string | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadEnrollments = useCallback(async () => {
    setErrorMessage(null);
    try {
      const resp = await listAdminEnrollments();
      setItems(resp.items);
      setTotal(resp.total);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível carregar a fila de matrículas.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEnrollments();
  }, [loadEnrollments]);

  async function handleApproveDoc(docId: string) {
    setFeedback(null);
    setErrorMessage(null);
    setBusyKey(docId);
    try {
      await reviewEnrollmentDocument(docId, { review_status: "aprovado" });
      setActiveNoteDocId(null);
      setFeedback("Documento aprovado.");
      await loadEnrollments();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError ? error.message : "Erro ao aprovar documento.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleRequestCorrection(docId: string) {
    const note = (noteInputs[docId] ?? "").trim();
    if (!note) {
      setErrorMessage("Informe a orientação de correção antes de enviar.");
      return;
    }

    setFeedback(null);
    setErrorMessage(null);
    setBusyKey(docId);
    try {
      await reviewEnrollmentDocument(docId, {
        review_status: "pendencia_correcao",
        review_note: note,
      });
      setActiveNoteDocId(null);
      setNoteInputs((prev) => ({ ...prev, [docId]: "" }));
      setFeedback("Pendência registrada e visível ao candidato.");
      await loadEnrollments();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível registrar a pendência.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleConfirmEnrollment(appId: string) {
    setFeedback(null);
    setErrorMessage(null);
    setBusyKey(appId);
    try {
      const confirmed = await confirmEnrollment(appId);
      setFeedback(
        `Matrícula confirmada para ${confirmed.application.user_name} (perfil ${confirmed.application.user_role}).`,
      );
      await loadEnrollments();
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível confirmar a matrícula.",
      );
    } finally {
      setBusyKey(null);
    }
  }

  // Membros recebem só nome, turma e documentos: e-mail, nascimento e responsável
  // ficam com ADM. Sem e-mail na resposta, a tela mostra apenas o que veio.
  const isReducedView =
    items.length > 0 && items.every((item) => !item.application.user_email);
  const hiddenCount = Math.max(total - items.length, 0);

  return (
    <div className="space-y-6">
      <section className="rounded-tr-[2rem] bg-secondary p-6 text-white">
        <h2 className="font-display text-2xl font-semibold text-white">
          Fila de convocados e matrículas ({Math.max(total, items.length)})
        </h2>
        <p className="mt-1 text-sm text-alternative">
          Conferência documental, ADM e Membros
        </p>
        <p className="mt-1 text-sm text-white/85">
          Valide os 3 documentos obrigatórios e confirme a matrícula para
          promover automaticamente a conta do candidato para Aluno.
        </p>
        {isReducedView && (
          <p className="mt-2 text-sm text-white/85">
            Visão reduzida: e-mail, data de nascimento e dados do responsável
            aparecem apenas para ADM.
          </p>
        )}
      </section>

      {hiddenCount > 0 && (
        <div
          role="status"
          className="rounded-tr-[1.25rem] border border-dados/40 bg-dados/15 px-4 py-3 text-sm font-medium text-secondary"
        >
          Mostrando {items.length} de {total} matrículas. As demais não cabem em
          uma única carga; avise a coordenação técnica para paginar esta tela.
        </div>
      )}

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

      {loading ? (
        <p className="text-sm text-secondary">
          Carregando matrículas...
        </p>
      ) : items.length === 0 ? (
        <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 text-sm text-text">
          Ainda não há candidatos convocados nesta edição.
        </section>
      ) : (
        <div className="space-y-5">
          {items.map((item) => {
            const app = item.application;
            const docsByType = new Map(
              item.documents.map((d) => [d.doc_type, d]),
            );
            const appMeta = APPLICATION_STATUS_META[app.status];
            const isConfirmBusy = busyKey === app.id;

            return (
              <section
                key={app.id}
                className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
              >
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-secondary/15 pb-4">
                  <div>
                    <h3 className="font-display text-xl font-semibold text-text">
                      {app.user_name}
                    </h3>
                    <p className="mt-0.5 text-sm text-text">
                      {app.user_email ? `${app.user_email} · ` : ""}Turma:{" "}
                      <strong>{app.assigned_course_name ?? "—"}</strong>
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-tl-[0.6rem] border border-secondary/20 bg-surface px-2.5 py-0.5 text-sm font-medium text-secondary">
                      Conta: {ROLE_LABELS[app.user_role]}
                    </span>
                    <span
                      className={`inline-flex rounded-tl-[0.6rem] border px-3 py-0.5 text-sm font-medium ${appMeta.badgeClass}`}
                    >
                      {appMeta.label}
                    </span>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-3 lg:grid-cols-3">
                  {DOC_ORDER.map((docType) => {
                    const doc = docsByType.get(docType);
                    const meta = DOC_TYPE_META[docType];
                    const reviewMeta = doc
                      ? DOC_REVIEW_STATUS_META[doc.review_status]
                      : null;

                    return (
                      <div
                        key={docType}
                        className="flex flex-col justify-between rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4"
                      >
                        <div>
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-sm font-semibold text-secondary">
                              {meta.title}
                            </p>
                            {reviewMeta && (
                              <span
                                className={`shrink-0 rounded-tl-[0.6rem] border px-2 py-0.5 text-sm font-medium ${reviewMeta.badgeClass}`}
                              >
                                {reviewMeta.label}
                              </span>
                            )}
                          </div>

                          {doc ? (
                            <div className="mt-2 space-y-1.5 text-sm">
                              <p className="truncate text-sm text-text">
                                {doc.original_filename}
                              </p>
                              <a
                                href={getEnrollmentDocumentDownloadUrl(doc.id)}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-block font-semibold text-secondary underline decoration-secondary underline-offset-4 hover:text-secondary"
                              >
                                Baixar arquivo
                              </a>
                              {doc.review_note && (
                                <p className="rounded-tr-[0.95rem] border border-dados/40 bg-dados/15 p-2 text-sm text-secondary">
                                  {doc.review_note}
                                </p>
                              )}
                            </div>
                          ) : (
                            <p className="mt-2 text-sm text-text/60">
                              Aguardando envio pelo candidato.
                            </p>
                          )}
                        </div>

                        {doc && (
                          <div className="mt-4 space-y-2 border-t border-secondary/10 pt-3">
                            <div className="flex flex-wrap gap-2">
                              <button
                                type="button"
                                disabled={
                                  busyKey === doc.id ||
                                  doc.review_status === "aprovado"
                                }
                                onClick={() => handleApproveDoc(doc.id)}
                                className="font-display rounded-tr-[0.95rem] bg-computacao px-3 py-1.5 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-55"
                              >
                                {doc.review_status === "aprovado"
                                  ? "Aprovado"
                                  : "Aprovar"}
                              </button>
                              <button
                                type="button"
                                disabled={busyKey === doc.id}
                                onClick={() =>
                                  setActiveNoteDocId((prev) =>
                                    prev === doc.id ? null : doc.id,
                                  )
                                }
                                className="font-display rounded-tr-[0.95rem] border border-secondary/20 bg-background px-3 py-1.5 text-sm font-medium text-secondary hover:border-secondary transition-colors"
                              >
                                Pedir correção
                              </button>
                            </div>

                            {activeNoteDocId === doc.id && (
                              <div className="space-y-2 pt-1">
                                <input
                                  type="text"
                                  value={noteInputs[doc.id] ?? ""}
                                  onChange={(event) =>
                                    setNoteInputs((prev) => ({
                                      ...prev,
                                      [doc.id]: event.target.value,
                                    }))
                                  }
                                  placeholder="Motivo da pendência..."
                                  className="w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-2.5 py-1.5 text-sm focus:border-secondary"
                                />
                                <button
                                  type="button"
                                  disabled={busyKey === doc.id}
                                  onClick={() => handleRequestCorrection(doc.id)}
                                  className="font-display rounded-tr-[0.95rem] bg-dados px-3 py-1.5 text-sm font-medium text-secondary transition-colors"
                                >
                                  Enviar pendência
                                </button>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>

                {app.status === "convocado" && (
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-secondary/10 pt-4">
                    <span className="text-sm text-text">
                      {item.ready_to_confirm
                        ? "Todos os 3 documentos aprovados. Pronto para confirmar matrícula."
                        : "Aprove os 3 documentos obrigatórios para liberar a confirmação."}
                    </span>
                    <button
                      type="button"
                      disabled={!item.ready_to_confirm || isConfirmBusy}
                      onClick={() => handleConfirmEnrollment(app.id)}
                      className="rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {isConfirmBusy
                        ? "Confirmando..."
                        : "Confirmar matrícula e ativar Aluno"}
                    </button>
                  </div>
                )}
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
