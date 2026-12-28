import type { AdminApplicationItem } from "@/lib/api";
import { GRADE_LEVEL_LABELS, SCHOOL_TYPE_LABELS } from "@/lib/selection-labels";

function simOuNao(value: boolean | null): string | null {
  return value === null ? null : value ? "Sim" : "Não";
}

/** Respostas do formulário de inscrição, para a coordenação. */
export default function ApplicationAnswers({
  application,
}: {
  application: AdminApplicationItem;
}) {
  const guardian = [application.guardian_name, application.guardian_email]
    .filter(Boolean)
    .join(", ");
  const answers: Array<[string, string | null]> = [
    ["Escola", application.school_name],
    ["Rede", SCHOOL_TYPE_LABELS[application.school_type]],
    ["Série no início das aulas", GRADE_LEVEL_LABELS[application.grade_level]],
    [
      "Nascimento",
      application.birth_date.split("-").reverse().join("/"),
    ],
    ["Município", application.city],
    ["Bairro", application.neighborhood],
    ["Pode vir aos sábados", simOuNao(application.available_saturdays)],
    ["Instituição parceira", application.partner_institution],
    ["Edição anterior", application.previous_edition_note],
    ["Responsável legal", guardian],
    ["Conquistas", application.achievements],
  ];

  return (
    <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
      {answers.map(
        ([label, value]) =>
          value && (
            <div
              key={label}
              className={label === "Conquistas" ? "sm:col-span-full" : undefined}
            >
              <dt className="text-secondary">{label}</dt>
              <dd className="mt-0.5 whitespace-pre-line break-words font-medium text-text">
                {value}
              </dd>
            </div>
          ),
      )}
    </dl>
  );
}
