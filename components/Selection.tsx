import { EDITION_CONFIG } from "@/config/edition";

const SELECTION_STEPS = [
  {
    number: 1,
    title: "Inscrição online",
    description:
      "Na abertura do ciclo, os candidatos preenchem o formulário de inscrição — indicando 1ª e 2ª opção nos cursos extensivos — enquanto egressos podem solicitar reingresso em vagas adicionais.",
  },
  {
    number: 2,
    title: "Prova classificatória online",
    description:
      "Quando necessário para compor as turmas, os candidatos realizam uma avaliação objetiva online com questões estruturadas de raciocínio matemático.",
  },
  {
    number: 3,
    title: "Convocação e matrícula",
    description:
      "Os aprovados recebem convocação para confirmar a vaga, enviar os termos de autorização necessários e ativar o acesso à área do aluno.",
  },
  {
    number: 4,
    title: "Início das aulas no campus",
    description:
      "Os matriculados iniciam os encontros presenciais aos sábados no Porto Maravalley, acompanhando materiais e frequência ao longo do semestre.",
  },
];

export default function Selection() {
  return (
    <section
      id="selecao"
      className="border-b border-secondary/15 bg-alternative/40 px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mx-auto grid max-w-6xl grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-5">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-secondary">
            06 / Processo seletivo
          </p>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Etapas para ingressar
          </h2>
          <p className="mt-4 text-base leading-relaxed text-text/85">
            O processo seletivo foi desenhado para ser claro e acessível a
            estudantes de escolas públicas e privadas interessados em matemática
            avançada.
          </p>

          <div className="mt-6 rounded-2xl border border-secondary/15 bg-surface p-5 shadow-sm">
            <p className="font-mono text-xs font-semibold text-primary">
              {EDITION_CONFIG.registrationBadge}
            </p>
            <p className="mt-2 text-sm leading-relaxed text-text/80">
              {EDITION_CONFIG.vacanciesDetail}
            </p>
            <p className="mt-3 font-mono text-xs text-secondary/75">
              {EDITION_CONFIG.scheduleSummary}
            </p>
            <div className="mt-4">
              <a
                href="#contato"
                className="inline-flex items-center gap-2 rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-primary"
              >
                Tirar dúvidas por e-mail
                <span aria-hidden="true">→</span>
              </a>
            </div>
          </div>
        </div>

        <ol className="space-y-5 lg:col-span-7">
          {SELECTION_STEPS.map((step, index) => (
            <li key={step.number} className="flex gap-4 sm:gap-6">
              <div className="flex flex-col items-center">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-secondary font-mono text-sm font-bold text-white shadow-sm">
                  {String(step.number).padStart(2, "0")}
                </div>
                {index < SELECTION_STEPS.length - 1 && (
                  <div
                    aria-hidden="true"
                    className="mt-2 w-px flex-1 bg-secondary/25"
                  />
                )}
              </div>

              <div className="flex-1 rounded-2xl border border-secondary/15 bg-surface p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-secondary">
                  {step.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-text/80 sm:text-base">
                  {step.description}
                </p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
