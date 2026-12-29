"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import GradingFieldset from "@/components/activities/GradingFieldset";
import MathField from "@/components/MathField";
import {
  updateActivity,
  type ActivityKind,
  type FeedbackMoment,
  type StaffActivity,
} from "@/lib/activities";
import {
  ACTIVITY_KIND_LABELS,
  FEEDBACK_LABELS,
  shareOfAverage,
} from "@/lib/activity-text";
import { errorText } from "@/lib/api";
import { fromLocalInputValue, toLocalInputValue } from "@/lib/date-time";
import { numberText } from "@/lib/text";

/** Tudo o que o professor define, fora as questões. */
export default function ActivityRules({
  activity,
  onActivity,
}: {
  activity: StaffActivity;
  onActivity: (activity: StaffActivity) => void;
}) {
  const [form, setForm] = useState({
    title: activity.title,
    kind: activity.kind,
    instructions: activity.instructions,
    grading: activity.grading,
    weight: String(activity.weight),
    max_score: String(activity.max_score),
    column_id: activity.column_id ?? "",
    missing_counts_zero: activity.missing_counts_zero,
    opens_at: toLocalInputValue(activity.opens_at),
    due_at: toLocalInputValue(activity.due_at),
    time_limit_minutes: String(activity.time_limit_minutes ?? ""),
    max_attempts: String(activity.max_attempts),
    feedback: activity.feedback,
  });
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const graded = form.grading !== "sem_nota";
  const hasDueDate = form.due_at !== "";
  const { columns } = activity;
  const ownColumn = columns.find(({ id }) => id === activity.column_id);
  // Depois de publicada, a atividade fica com a coluna dela, criada na publicação ou escolhida
  // antes aqui.
  const columnIsFixed = activity.published && ownColumn !== undefined;
  const columnId = columnIsFixed ? ownColumn.id : form.column_id || null;
  const choosableColumns = columns.filter(
    (column) =>
      column === ownColumn || (!column.activity_id && !column.has_grades),
  );
  const share = shareOfAverage(Number(form.weight), columns, columnId);

  function change(changes: Partial<typeof form>) {
    setSaved(false);
    setForm((current) => ({ ...current, ...changes }));
  }

  function handleColumn(columnId: string) {
    const column = columns.find(({ id }) => id === columnId);
    change({
      column_id: columnId,
      // Começa com o que o professor já tinha posto na coluna.
      ...(column && {
        weight: String(column.weight),
        max_score: String(column.max_score),
      }),
    });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setSaved(false);
    setErrorMessage(null);
    try {
      onActivity(
        await updateActivity(activity.id, {
          ...form,
          weight: Number(form.weight),
          max_score: Number(form.max_score),
          column_id: graded ? columnId : null,
          missing_counts_zero: graded && hasDueDate && form.missing_counts_zero,
          opens_at: fromLocalInputValue(form.opens_at),
          due_at: fromLocalInputValue(form.due_at),
          time_limit_minutes: Number(form.time_limit_minutes) || null,
          max_attempts: Number(form.max_attempts),
        }),
      );
      setSaved(true);
    } catch (error) {
      setErrorMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="cartao space-y-7 p-5 sm:p-6">
      <div className="grid gap-4 sm:grid-cols-[2fr_1fr]">
        <label>
          <span className="rotulo-campo mb-1.5">Título</span>
          <input
            type="text"
            required
            minLength={2}
            maxLength={140}
            value={form.title}
            onChange={(event) => change({ title: event.target.value })}
            className="campo-compacto"
          />
        </label>
        <label>
          <span className="rotulo-campo mb-1.5">Formato</span>
          <select
            value={form.kind}
            onChange={(event) =>
              change({ kind: event.target.value as ActivityKind })
            }
            className="campo-compacto"
          >
            {Object.entries(ACTIVITY_KIND_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <div className="sm:col-span-2">
          <MathField
            label="Instruções (opcional)"
            hint="O aluno lê antes de começar."
            value={form.instructions}
            onChange={(instructions) => change({ instructions })}
            rows={3}
            maxLength={4000}
          />
        </div>
      </div>

      <div>
        <GradingFieldset
          value={form.grading}
          onChange={(grading) => change({ grading })}
        />
        {graded && (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <label>
              <span className="rotulo-campo mb-1.5">Peso na média</span>
              <input
                type="number"
                required
                min={0.1}
                max={20}
                step="any"
                value={form.weight}
                onChange={(event) => change({ weight: event.target.value })}
                aria-describedby="parte-da-media"
                className="campo-compacto"
              />
              <span
                id="parte-da-media"
                className="mt-1 block text-sm text-text"
              >
                {Number(form.weight) > 0 &&
                  `${Math.round(share * 100)}% da média, contando as avaliações que a turma já tem.`}
              </span>
            </label>
            <label>
              <span className="rotulo-campo mb-1.5">Nota máxima</span>
              <input
                type="number"
                required
                min={1}
                max={100}
                step="any"
                value={form.max_score}
                onChange={(event) => change({ max_score: event.target.value })}
                className="campo-compacto"
              />
              <span className="mt-1 block text-sm text-text">
                Quem faz todos os pontos fica com{" "}
                {numberText(Number(form.max_score))}.
              </span>
            </label>
            <div className="sm:col-span-2">
              {columnIsFixed ? (
                <>
                  <p className="rotulo-campo mb-1.5">
                    Coluna na planilha de notas
                  </p>
                  <p className="text-base text-text">
                    {ownColumn.title}, em{" "}
                    <Link
                      href={`/painel/notas?turma=${activity.course_id}`}
                      className="link-texto"
                    >
                      Notas
                    </Link>
                  </p>
                </>
              ) : (
                <label>
                  <span className="rotulo-campo mb-1.5">
                    Coluna na planilha de notas
                  </span>
                  <select
                    value={form.column_id}
                    onChange={(event) => handleColumn(event.target.value)}
                    className="campo-compacto"
                  >
                    <option value="">
                      Criar uma, com o título da atividade
                    </option>
                    {choosableColumns.map((column) => (
                      <option key={column.id} value={column.id}>
                        Usar a coluna {column.title}, que está vazia
                      </option>
                    ))}
                  </select>
                  <span className="mt-1 block text-sm text-text">
                    A coluna fica com o título, o peso e a nota máxima daqui.
                  </span>
                </label>
              )}
            </div>
          </div>
        )}
      </div>

      <fieldset>
        <legend className="font-display text-lg font-semibold text-text">
          Prazo e tentativas
        </legend>
        <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <label>
            <span className="rotulo-campo mb-1.5">Abre em</span>
            <input
              type="datetime-local"
              value={form.opens_at}
              onChange={(event) => change({ opens_at: event.target.value })}
              className="campo-compacto"
            />
            <span className="mt-1 block text-sm text-text">
              Vazio: abre quando você publicar.
            </span>
          </label>
          <label>
            <span className="rotulo-campo mb-1.5">Prazo de entrega</span>
            <input
              type="datetime-local"
              value={form.due_at}
              onChange={(event) => change({ due_at: event.target.value })}
              className="campo-compacto"
            />
            <span className="mt-1 block text-sm text-text">
              Vazio: sem prazo. Quando acaba, o site entrega o que estiver
              salvo.
            </span>
          </label>
          <label>
            <span className="rotulo-campo mb-1.5">
              Tempo de prova, em minutos
            </span>
            <input
              type="number"
              min={1}
              max={600}
              value={form.time_limit_minutes}
              onChange={(event) =>
                change({ time_limit_minutes: event.target.value })
              }
              className="campo-compacto"
            />
            <span className="mt-1 block text-sm text-text">
              Conta de quando o aluno começa. Vazio: sem limite.
            </span>
          </label>
          <label>
            <span className="rotulo-campo mb-1.5">Tentativas</span>
            <input
              type="number"
              required
              min={1}
              max={10}
              value={form.max_attempts}
              onChange={(event) => change({ max_attempts: event.target.value })}
              className="campo-compacto"
            />
            <span className="mt-1 block text-sm text-text">Vale a melhor.</span>
          </label>
        </div>
        {graded && (
          <label className="mt-4 flex items-start gap-3 text-base">
            <input
              type="checkbox"
              disabled={!hasDueDate}
              checked={hasDueDate && form.missing_counts_zero}
              onChange={(event) =>
                change({ missing_counts_zero: event.target.checked })
              }
              className="mt-1 size-4 shrink-0 accent-secondary"
            />
            <span>
              Dar zero a quem não entregar até o prazo
              <span className="block text-sm text-text">
                Sem marcar, quem não entregou fica sem nota, e a atividade não
                entra na média dele.
              </span>
            </span>
          </label>
        )}
      </fieldset>

      <label className="block max-w-md">
        <span className="rotulo-campo mb-1.5">
          Quando o aluno vê {graded ? "a nota e a correção" : "a correção"}
        </span>
        <select
          value={form.feedback}
          onChange={(event) =>
            change({ feedback: event.target.value as FeedbackMoment })
          }
          className="campo-compacto"
        >
          {Object.entries(FEEDBACK_LABELS).map(([value, label]) => (
            <option
              key={value}
              value={value}
              disabled={value === "apos_prazo" && !hasDueDate}
            >
              {label}
            </option>
          ))}
        </select>
        {form.feedback === "ao_entregar" &&
          (form.kind === "prova" || form.kind === "teste") && (
            <span className="mt-1 block text-sm text-text">
              Quem entrega primeiro já vê o gabarito. Para a turma toda ver
              junto, defina o prazo e escolha &quot;Depois do prazo de
              entrega&quot;.
            </span>
          )}
      </label>

      {errorMessage && (
        <p role="alert" className="aviso aviso-erro">
          {errorMessage}
        </p>
      )}
      {saved && (
        <p role="status" className="aviso aviso-ok">
          Regras salvas.
          {activity.published &&
            graded &&
            " As notas que o site lançou acompanham a mudança."}
        </p>
      )}
      <button
        type="submit"
        disabled={busy}
        className="botao botao-pequeno botao-principal"
      >
        {busy ? "Salvando..." : "Salvar regras"}
      </button>
    </form>
  );
}
