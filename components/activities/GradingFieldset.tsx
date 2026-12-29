import type { ActivityGrading } from "@/lib/activities";
import { GRADING_CHOICES } from "@/lib/activity-text";

/** Como a atividade vai ser avaliada: a escolha que a liga, ou não, à planilha de notas. */
export default function GradingFieldset({
  value,
  onChange,
}: {
  value: ActivityGrading;
  onChange: (value: ActivityGrading) => void;
}) {
  return (
    <fieldset>
      <legend className="font-display text-lg font-semibold text-text">
        Como vai ser avaliada
      </legend>
      <div className="mt-3 grid gap-3 md:grid-cols-3">
        {GRADING_CHOICES.map((choice) => (
          <label
            key={choice.value}
            className="cartao-item flex cursor-pointer items-start gap-3 p-4 has-checked:border-secondary has-checked:bg-alternative/40"
          >
            <input
              type="radio"
              name="avaliacao"
              value={choice.value}
              checked={value === choice.value}
              onChange={() => onChange(choice.value)}
              className="mt-1 size-4 shrink-0 accent-secondary"
            />
            <span>
              <span className="block font-medium text-text">
                {choice.label}
              </span>
              <span className="mt-1 block text-sm leading-relaxed text-text">
                {choice.description}
              </span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
