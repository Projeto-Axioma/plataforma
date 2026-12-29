import Link from "next/link";
import Friso from "@/components/Friso";
import Peca from "@/components/Peca";
import type { PublicEditionView } from "@/lib/edition";

const ETAPAS = [
  {
    titulo: "Inscrição online",
    descricao:
      "Preencha o formulário e escolha entre os minicursos e um curso longo. No curso longo, indique também uma 2ª opção, para o caso de não haver vaga na primeira. Quem já participou pode pedir reingresso.",
    fundo: "text-secondary",
    numero: "text-white",
  },
  {
    titulo: "Prova online, se necessária",
    descricao:
      "Se a equipe precisar classificar os candidatos para formar as turmas, haverá uma prova com questões objetivas de raciocínio matemático.",
    fundo: "text-computacao",
    numero: "text-text",
  },
  {
    titulo: "Convocação e matrícula",
    descricao:
      "Ao receber a convocação, confirme a vaga e envie os termos de autorização solicitados para ativar o acesso à área do aluno.",
    fundo: "text-dados",
    numero: "text-text",
  },
  {
    titulo: "Início das aulas no campus",
    descricao:
      "Os encontros acontecem aos sábados no Porto Maravalley, no Rio de Janeiro. No painel, você acompanha os materiais e a frequência ao longo do ciclo.",
    fundo: "text-fisica",
    numero: "text-white",
  },
];

function AcoesDaSelecao({ edition }: { edition: PublicEditionView }) {
  if (edition.registrationOpen) {
    return (
      <>
        <Link href="/cadastro" className="botao botao-principal">
          Criar conta e fazer inscrição
        </Link>
        <p className="text-[1.0625rem]">
          Já tem conta?{" "}
          <Link href="/painel/selecao" className="link-texto">
            Acompanhar inscrição
          </Link>
        </p>
      </>
    );
  }

  return edition.examOpen ? (
    <Link href="/painel/selecao" className="botao botao-principal">
      Acessar prova online
    </Link>
  ) : (
    <Link href="/entrar" className="botao botao-principal">
      Área do candidato
    </Link>
  );
}

export default function Selection({ edition }: { edition: PublicEditionView }) {
  return (
    <section id="selecao" className="px-4 py-10 sm:px-6 lg:px-12 lg:pb-20 lg:pt-14">
      <div className="mx-auto grid max-w-pagina items-start gap-12 lg:grid-cols-[5fr_6fr] lg:gap-16 xl:gap-24">
        <div>
          <Friso variante={1} />
          <h1 className="mt-5 font-display text-4xl font-semibold leading-[1.06] tracking-tight sm:text-6xl lg:text-[clamp(2.75rem,4.3vw,3.75rem)]">
            Como participar da seleção
          </h1>
          <p className="mt-5 max-w-[52ch] text-lg leading-normal">
            O Axioma recebe estudantes do 8º&nbsp;ano do fundamental ao
            3º&nbsp;ano do médio de escolas públicas e particulares.
          </p>

          <div className="mt-7 border-t-2 border-secondary pt-6">
            <h2 className="font-display text-2xl font-semibold leading-tight text-secondary">
              {edition.registrationBadge}
            </h2>
            <div className="mt-5 flex flex-col items-start gap-4">
              <AcoesDaSelecao edition={edition} />
            </div>
            <p className="mt-6 max-w-[58ch] text-[1.0625rem] leading-normal">
              {edition.vacanciesDetail}
            </p>
            <p className="mt-3 text-[1.0625rem] leading-normal">
              {edition.scheduleSummary}
            </p>
            <Link href="/contato" className="link-texto mt-3 inline-flex min-h-11 items-center text-lg">
              Tirar dúvidas por e-mail
            </Link>
          </div>
        </div>

        <div>
          <h2 className="font-display text-3xl font-semibold tracking-tight sm:text-4xl">
            Etapas da seleção
          </h2>
          <ol className="mt-6 divide-y divide-secondary/25">
            {ETAPAS.map((etapa, index) => (
              <li key={etapa.titulo} className="group flex gap-4 py-6 first:pt-0 last:pb-0 sm:gap-6">
                <div aria-hidden="true" className="arco-sobe relative aspect-[4/5] w-11 shrink-0 self-start sm:w-14">
                  <Peca forma="arco" className={`w-full ${etapa.fundo}`} />
                  <span className={`absolute inset-x-0 bottom-2 text-center font-display text-2xl font-bold leading-none sm:bottom-3 sm:text-3xl ${etapa.numero}`}>
                    {index + 1}
                  </span>
                </div>
                <div className="max-w-[58ch]">
                  <h3 className="font-display text-2xl font-semibold leading-tight">
                    {etapa.titulo}
                  </h3>
                  <p className="mt-2 text-[1.0625rem] leading-normal">
                    {etapa.descricao}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
