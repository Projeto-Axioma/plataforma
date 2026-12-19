import Link from "next/link";
import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import { getFallbackPublicEdition, type PublicEditionView } from "@/lib/edition";

const SELECTION_STEPS = [
  {
    title: "Inscrição online",
    description:
      "Na abertura do ciclo, os candidatos preenchem o formulário de inscrição, indicando 1ª e 2ª opção nos cursos longos. Egressos podem solicitar reingresso em vagas adicionais.",
    fundo: "text-secondary",
    numero: "text-white",
  },
  {
    title: "Prova classificatória online",
    description:
      "Quando necessário para compor as turmas, os candidatos realizam uma avaliação objetiva online com questões estruturadas de raciocínio matemático.",
    fundo: "text-computacao",
    numero: "text-text",
  },
  {
    title: "Convocação e matrícula",
    description:
      "Os aprovados recebem convocação para confirmar a vaga, enviar os termos de autorização necessários e ativar o acesso à área do aluno.",
    fundo: "text-dados",
    numero: "text-text",
  },
  {
    title: "Início das aulas no campus",
    description:
      "Os matriculados iniciam os encontros presenciais aos sábados no Porto Maravalley, acompanhando materiais e frequência ao longo do semestre.",
    fundo: "text-fisica",
    numero: "text-white",
  },
];

export default function Selection({
  edition = getFallbackPublicEdition(),
}: {
  edition?: PublicEditionView;
}) {
  return (
    <section id="selecao" className="px-4 pb-16 pt-10 sm:px-6 lg:px-12 lg:pb-24 lg:pt-14">
      <div className="mx-auto grid max-w-pagina grid-cols-1 gap-12 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-5">
          <Friso variante={1} />
          <h1 className="mt-6 font-display text-4xl font-semibold leading-[1.06] tracking-tight text-text sm:text-6xl">
            Etapas para ingressar
          </h1>
          <p className="mt-5 text-lg leading-relaxed text-text">
            O processo seletivo foi desenhado para ser claro e acessível a
            estudantes de escolas públicas e privadas interessados em matemática
            avançada.
          </p>

          <div className="mt-9 border-t-2 border-secondary pt-6">
            <p className="font-display text-xl font-semibold text-text">
              {edition.registrationBadge}
            </p>
            <p className="mt-3 text-[1.0625rem] leading-relaxed text-text">
              {edition.vacanciesDetail}
            </p>
            <p className="mt-3 text-[1.0625rem] leading-relaxed text-text">
              {edition.scheduleSummary}
            </p>
            {edition.registrationOpen ? (
              <div className="mt-6 space-y-4">
                <div className="flex flex-wrap items-center gap-3">
                  <Link href="/cadastro" className="botao botao-principal">
                    Criar conta e inscrever-se
                  </Link>
                  <Link href="/painel/selecao" className="botao botao-contorno">
                    Já tenho conta · Ir à seleção
                  </Link>
                </div>
                <p className="text-base text-text">
                  <Link href="/contato" className="link-texto">
                    Tirar dúvidas por e-mail
                  </Link>
                </p>
              </div>
            ) : edition.examOpen ? (
              <div className="mt-6 flex flex-wrap items-center gap-3">
                <Link href="/painel/selecao" className="botao botao-principal">
                  Acessar prova on-line
                </Link>
                <Link href="/contato" className="botao botao-contorno">
                  Tirar dúvidas por e-mail
                </Link>
              </div>
            ) : (
              <div className="mt-6 flex flex-wrap items-center gap-3">
                <Link href="/contato" className="botao botao-principal">
                  Tirar dúvidas por e-mail
                </Link>
                <Link href="/entrar" className="botao botao-contorno">
                  Área do candidato
                </Link>
              </div>
            )}
          </div>
        </div>

        <ol className="space-y-9 lg:col-span-7 lg:pt-3">
          {SELECTION_STEPS.map((step, index) => (
            <li key={step.title} className="group flex gap-5 sm:gap-7">
              <div className="arco-sobe relative h-[4.6rem] w-[3.7rem] shrink-0">
                <Peca
                  forma="arco"
                  className={`absolute inset-0 h-full w-full ${step.fundo}`}
                />
                <span
                  className={`absolute inset-x-0 bottom-2.5 text-center font-display text-3xl font-bold leading-none ${step.numero}`}
                >
                  {index + 1}
                </span>
              </div>

              <div className="min-w-0 flex-1">
                <h2 className="font-display text-2xl font-semibold leading-tight text-text">
                  {step.title}
                </h2>
                <p className="mt-2.5 text-[1.0625rem] leading-relaxed text-text">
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
