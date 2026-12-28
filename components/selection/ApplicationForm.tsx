"use client";

import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";
import { EDITION_CONFIG } from "@/config/edition";
import { COURSES_CATALOG } from "@/data/courses";
import {
  BAIRROS_DO_RIO,
  MUNICIPIOS_METROPOLITANOS,
  bairroPadronizado,
} from "@/data/localidades";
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
  closedRegistrationNotice,
  registrationPhase,
} from "@/lib/edition-badge";
import {
  GRADE_LEVEL_LABELS,
  MIN_APPLICANT_AGE,
  REGULATION_TITLE,
  SCHOOL_TYPE_LABELS,
  isMinorFromBirthDate,
} from "@/lib/selection-labels";

const RIO = "Rio de Janeiro";
const OUTRO_MUNICIPIO = "outro";

/** Primeira frase da ementa do catálogo, que basta para lembrar do que trata o curso. */
function courseLine(name: string): string | undefined {
  const summary = COURSES_CATALOG.find((c) => c.title === name)?.summary;
  return summary && `${summary.split(". ")[0].replace(/\.$/, "")}.`;
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="border-t border-secondary/20 pt-6">
      {/* O float tira a legenda de cima da borda e mantém o nome do grupo. */}
      <legend className="float-left mb-4 w-full font-display text-xl font-semibold text-text">
        {title}
      </legend>
      <div className="clear-both space-y-5">{children}</div>
    </fieldset>
  );
}

function Field({
  id,
  label,
  hint,
  className,
  children,
}: {
  id: string;
  label: string;
  hint?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={className}>
      <label htmlFor={id} className="rotulo-campo mb-1.5">
        {label}
      </label>
      {children}
      {hint && (
        <p id={`${id}-hint`} className="mt-1.5 text-sm text-text">
          {hint}
        </p>
      )}
    </div>
  );
}

/** Cartão de escolha única, com o botão de rádio à vista. */
function Choice({
  name,
  title,
  checked,
  onSelect,
  children,
}: {
  name: string;
  title: string;
  checked: boolean;
  onSelect: () => void;
  children?: ReactNode;
}) {
  return (
    <label className="cartao-item flex cursor-pointer items-start gap-3 p-4 transition-colors hover:border-secondary has-checked:border-secondary has-checked:bg-primary/12">
      <input
        type="radio"
        name={name}
        required
        checked={checked}
        onChange={onSelect}
        className="mt-1 size-4 shrink-0 accent-secondary"
      />
      <span>
        <span className="block font-display text-lg font-semibold leading-snug text-secondary">
          {title}
        </span>
        {children && (
          <span className="mt-1 block text-[0.9375rem] leading-normal text-text">
            {children}
          </span>
        )}
      </span>
    </label>
  );
}

function Check({
  name,
  title,
  checked,
  onChange,
  required,
  children,
}: {
  name: string;
  title: string;
  checked?: boolean;
  onChange?: (checked: boolean) => void;
  required?: boolean;
  children?: ReactNode;
}) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <input
        type="checkbox"
        name={name}
        required={required}
        checked={checked}
        onChange={onChange && ((event) => onChange(event.target.checked))}
        className="mt-1 size-4 shrink-0 accent-secondary"
      />
      <span className="text-[0.9375rem] leading-normal text-text">
        <span className="block font-medium text-secondary">{title}</span>
        {children}
      </span>
    </label>
  );
}

interface ApplicationFormProps {
  selection: SelectionCurrentResponse;
  accountEmail: string;
  onCreated: (application: ApplicationPublic) => void;
}

/**
 * Formulário de inscrição. Nenhuma resposta vem preenchida: a idade decide se os dados
 * do responsável são pedidos, e uma escolha já marcada passaria por escolha da pessoa.
 */
export default function ApplicationForm({
  selection,
  accountEmail,
  onCreated,
}: ApplicationFormProps) {
  const { edition } = selection;
  const longCourses = selection.courses.filter(
    (c) => c.modality === "extensivo",
  );
  const phase = registrationPhase(edition, EDITION_CONFIG);

  const [modality, setModality] = useState<CourseModality | null>(null);
  const [firstChoice, setFirstChoice] = useState<string | null>(null);
  const [secondChoice, setSecondChoice] = useState<string | null>(null);
  const [wantsBoth, setWantsBoth] = useState(false);
  const [isReturning, setIsReturning] = useState(false);
  const [city, setCity] = useState("");
  const [saturdays, setSaturdays] = useState<boolean | null>(null);
  const [birthDate, setBirthDate] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const isLong = modality === "extensivo";
  const isMinor = isMinorFromBirthDate(birthDate);

  function chooseFirst(courseId: string) {
    setFirstChoice(courseId);
    if (secondChoice === courseId) setSecondChoice(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const municipio = city === OUTRO_MUNICIPIO ? text("other_city") : city;

    setErrorMessage(null);
    setSubmitting(true);
    try {
      const created = await createApplication({
        modality,
        is_returning_student: isReturning,
        first_choice_course_id: isLong ? firstChoice : null,
        second_choice_course_id: isLong ? secondChoice : null,
        wants_both_courses: isLong && wantsBoth,
        school_name: text("school_name"),
        school_type: text("school_type") as SchoolType,
        grade_level: text("grade_level") as GradeLevel,
        birth_date: birthDate,
        city: municipio,
        neighborhood: bairroPadronizado(municipio, text("neighborhood")),
        available_saturdays: saturdays,
        partner_institution: text("partner_institution") || null,
        achievements: text("achievements") || null,
        guardian_name: text("guardian_name") || null,
        guardian_email: text("guardian_email") || null,
        previous_edition_note: text("previous_edition_note") || null,
        accepts_regulation: data.has("accepts_regulation"),
        guardian_consent: data.has("guardian_consent"),
      });
      onCreated(created);
      // O formulário é longo e dá lugar a uma tela curta: sem isto, a pessoa cairia no
      // rodapé e não veria que a inscrição foi registrada.
      window.scrollTo({ top: 0, behavior: "instant" });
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

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-5 sm:p-8"
    >
      <h2 className="font-display text-2xl font-semibold text-text">
        Formulário de inscrição ({edition.code})
      </h2>

      {phase !== "aberta" && (
        <div role="status" className="aviso aviso-atencao mt-4">
          <p className="font-semibold">
            {closedRegistrationNotice(edition, EDITION_CONFIG)}
          </p>
          {phase === "em_breve" && (
            <p className="mt-1">
              Você já pode conhecer o formulário, mas o envio só será liberado
              na abertura. O que for preenchido antes não fica salvo.
            </p>
          )}
        </div>
      )}

      <div className="mt-6 space-y-8">
        <Section title="O que você quer cursar?">
          <div className="grid gap-3 sm:grid-cols-2">
            <Choice
              name="modality"
              title="Minicursos"
              checked={modality === "minicurso"}
              onSelect={() => setModality("minicurso")}
            >
              Você explora vários temas em sequência, com duas aulas por sábado.
              São recomendados a quem está no começo.{" "}
              {edition.minicursos_vacancies} vagas.
            </Choice>
            <Choice
              name="modality"
              title="Curso longo"
              checked={isLong}
              onSelect={() => setModality("extensivo")}
            >
              Você estuda um tema durante todo o ciclo, com uma aula por sábado e
              monitoria opcional. {edition.extensivo_vacancies_each} vagas em cada
              curso.
            </Choice>
          </div>

          {isLong && (
            <>
              <fieldset>
                <legend className="rotulo-campo mb-2">
                  Qual curso longo você quer fazer? (1ª opção)
                </legend>
                <div className="grid gap-3 md:grid-cols-3">
                  {longCourses.map((course) => (
                    <Choice
                      key={course.id}
                      name="first_choice"
                      title={course.name}
                      checked={firstChoice === course.id}
                      onSelect={() => chooseFirst(course.id)}
                    >
                      {courseLine(course.name)}
                    </Choice>
                  ))}
                </div>
                <p className="mt-2 text-sm text-text">
                  As ementas completas estão no{" "}
                  <Link
                    href="/catalogo#cursos-longos"
                    target="_blank"
                    className="font-medium underline"
                  >
                    catálogo de cursos
                  </Link>
                  .
                </p>
              </fieldset>

              {firstChoice && (
                <fieldset>
                  <legend className="rotulo-campo mb-2">
                    E a 2ª opção, se não houver vaga na 1ª?
                  </legend>
                  <div className="grid gap-3 sm:grid-cols-2">
                    {longCourses
                      .filter((course) => course.id !== firstChoice)
                      .map((course) => (
                        <Choice
                          key={course.id}
                          name="second_choice"
                          title={course.name}
                          checked={secondChoice === course.id}
                          onSelect={() => setSecondChoice(course.id)}
                        />
                      ))}
                  </div>
                </fieldset>
              )}

              {secondChoice && (
                <div className="cartao-item space-y-3 p-4">
                  <Check
                    name="wants_both"
                    title="Quero fazer os dois cursos ao mesmo tempo"
                    checked={wantsBoth}
                    onChange={setWantsBoth}
                  >
                    <strong className="font-semibold">
                      Fortemente não recomendado
                    </strong>{" "}
                    por causa da carga horária de cada curso longo.
                  </Check>
                  {wantsBoth && (
                    <p className="aviso aviso-atencao">
                      Só será possível se houver vaga nos dois cursos e os
                      horários forem compatíveis, o que ainda não está garantido.
                      Se não for possível, vale um curso só, na ordem das suas
                      opções.
                    </p>
                  )}
                </div>
              )}
            </>
          )}

          <div className="cartao-item space-y-4 p-4">
            <Check
              name="is_returning"
              title="Solicitar reingresso (egresso do Projeto Axioma)"
              checked={isReturning}
              onChange={setIsReturning}
            >
              Para quem já esteve matriculado em qualquer edição anterior
              (inclusive o ciclo piloto): não faz a prova online, ocupa vaga à
              parte e pode escolher qualquer curso, inclusive dois cursos
              longos, se houver compatibilidade de horários.
            </Check>
            {isReturning && (
              <Field
                id="previous-edition-note"
                label="Edição e turma cursadas anteriormente"
              >
                <input
                  id="previous-edition-note"
                  name="previous_edition_note"
                  type="text"
                  maxLength={240}
                  placeholder="Ex.: Ciclo 2026.2, Álgebra"
                  className="campo"
                />
              </Field>
            )}
          </div>
        </Section>

        <Section title="Onde você mora">
          <div className="grid gap-5 sm:grid-cols-2">
            <Field id="city" label="Município">
              <select
                id="city"
                required
                value={city}
                onChange={(event) => setCity(event.target.value)}
                autoComplete="address-level2"
                className="campo"
              >
                <option value="">Selecione</option>
                {MUNICIPIOS_METROPOLITANOS.map((name) => (
                  <option key={name}>{name}</option>
                ))}
                <option value={OUTRO_MUNICIPIO}>Outro município</option>
              </select>
            </Field>
            {city === OUTRO_MUNICIPIO && (
              <Field id="other-city" label="Qual município?">
                <input
                  id="other-city"
                  name="other_city"
                  type="text"
                  required
                  minLength={2}
                  maxLength={80}
                  className="campo"
                />
              </Field>
            )}
            <Field id="neighborhood" label="Bairro">
              <input
                id="neighborhood"
                name="neighborhood"
                type="text"
                required
                minLength={2}
                maxLength={120}
                list={city === RIO ? "bairros-do-rio" : undefined}
                autoComplete="address-level3"
                className="campo"
              />
              <datalist id="bairros-do-rio">
                {BAIRROS_DO_RIO.map((name) => (
                  <option key={name} value={name} />
                ))}
              </datalist>
            </Field>
          </div>
          <p className="text-sm text-text">
            Com o município e o bairro, sabemos de onde vêm os alunos e onde
            divulgar mais o projeto.
          </p>

          <fieldset>
            <legend className="rotulo-campo mb-1">
              Você pode vir às aulas aos sábados de manhã?
            </legend>
            <p className="mb-2 text-sm text-text">
              Elas são presenciais, no IMPA Tech (
              {EDITION_CONFIG.location.neighborhood}, Rio de Janeiro).{" "}
              {EDITION_CONFIG.scheduleSummary}
            </p>
            <div className="grid grid-cols-2 gap-3 sm:max-w-xs">
              <Choice
                name="saturdays"
                title="Sim"
                checked={saturdays === true}
                onSelect={() => setSaturdays(true)}
              />
              <Choice
                name="saturdays"
                title="Não"
                checked={saturdays === false}
                onSelect={() => setSaturdays(false)}
              />
            </div>
            {saturdays === false && (
              <p role="status" className="aviso aviso-atencao mt-3">
                Você pode se inscrever mesmo assim, mas todas as aulas são aos
                sábados e não há turma em outro dia.
              </p>
            )}
          </fieldset>
        </Section>

        <Section title="Escola e idade">
          <div className="grid gap-5 sm:grid-cols-2">
            <Field
              id="school-name"
              label="Nome da escola atual"
              className="sm:col-span-2"
            >
              <input
                id="school-name"
                name="school_name"
                type="text"
                required
                minLength={2}
                maxLength={180}
                placeholder="Ex.: Colégio Estadual / CAp / Instituto Federal"
                className="campo"
              />
            </Field>
            <Field id="school-type" label="Rede de ensino">
              <select
                id="school-type"
                name="school_type"
                required
                defaultValue=""
                className="campo"
              >
                <option value="">Selecione</option>
                {Object.entries(SCHOOL_TYPE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              id="grade-level"
              label="Série que estará cursando no início das aulas"
            >
              <select
                id="grade-level"
                name="grade_level"
                required
                defaultValue=""
                className="campo"
              >
                <option value="">Selecione</option>
                {Object.entries(GRADE_LEVEL_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              id="birth-date"
              label="Data de nascimento"
              hint={`Idade mínima de ${MIN_APPLICANT_AGE} anos na data da inscrição.`}
            >
              <input
                id="birth-date"
                type="date"
                required
                value={birthDate}
                onChange={(event) => setBirthDate(event.target.value)}
                autoComplete="bday"
                aria-describedby="birth-date-hint"
                className="campo"
              />
            </Field>
          </div>

          {isMinor && (
            <div className="grid gap-4 rounded-tr-[1.25rem] border border-dados/45 bg-dados/12 p-4 sm:grid-cols-2">
              <p className="text-sm font-medium text-secondary sm:col-span-2">
                Como você é menor de 18 anos, informe os dados do responsável
                legal (também exigido no termo de autorização):
              </p>
              <Field id="guardian-name" label="Nome do responsável legal">
                <input
                  id="guardian-name"
                  name="guardian_name"
                  type="text"
                  required
                  minLength={2}
                  maxLength={180}
                  placeholder="Nome completo"
                  className="campo"
                />
              </Field>
              <Field id="guardian-email" label="E-mail do responsável">
                <input
                  id="guardian-email"
                  name="guardian_email"
                  type="email"
                  required
                  placeholder="responsavel@exemplo.org"
                  className="campo"
                />
              </Field>
            </div>
          )}
        </Section>

        <Section title="Conquistas e instituição parceira">
          <Field
            id="achievements"
            label="Conquistas acadêmicas e em olimpíadas (opcional)"
            hint="Se for preciso, vamos pedir comprovantes. Não é necessário ter medalha para participar."
          >
            <textarea
              id="achievements"
              name="achievements"
              rows={4}
              maxLength={2000}
              placeholder="Ex.: medalhas e menções na OBMEP ou na OBM, boletim, prêmios, cursos"
              aria-describedby="achievements-hint"
              className="campo"
            />
          </Field>
          <Field
            id="partner-institution"
            label="Instituição parceira do Axioma que indicou você (opcional)"
          >
            <input
              id="partner-institution"
              name="partner_institution"
              type="text"
              maxLength={180}
              className="campo"
            />
          </Field>
        </Section>

        <Section title="Declarações">
          <p className="text-[0.9375rem] leading-normal text-text">
            Vamos falar com você pelo e-mail da sua conta:{" "}
            <strong className="break-all font-semibold">{accountEmail}</strong>.
          </p>
          <p className="text-[0.9375rem] leading-normal text-text">
            Leia o <strong>{REGULATION_TITLE}</strong> e a Chamada desta edição
            antes de enviar. Seus dados são tratados conforme a{" "}
            <Link
              href="/privacidade"
              target="_blank"
              className="font-medium underline"
            >
              política de privacidade
            </Link>
            .
          </p>
          <Check
            name="accepts_regulation"
            required
            title="Li e concordo com o Regulamento e a Chamada."
          />
          {isMinor && (
            <Check
              name="guardian_consent"
              required
              title="Declaro que meu responsável legal leu o Regulamento e a Chamada, está ciente desta inscrição e concorda com ela."
            />
          )}
          <p className="text-sm text-text">
            A data e a hora de cada declaração ficam registradas com a inscrição.
          </p>
        </Section>
      </div>

      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-6">
          {errorMessage}
        </p>
      )}

      <button
        type="submit"
        disabled={submitting || phase !== "aberta"}
        className="botao botao-principal mt-6 disabled:cursor-not-allowed disabled:opacity-55"
      >
        {phase === "em_breve"
          ? "Inscrições ainda não abertas"
          : phase === "encerrada"
            ? "Inscrições encerradas"
            : submitting
              ? "Registrando inscrição..."
              : `Enviar inscrição na Chamada ${edition.code}`}
      </button>
    </form>
  );
}
