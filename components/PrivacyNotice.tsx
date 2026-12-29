import Friso from "@/components/Friso";
import type { ReactNode } from "react";
import { EDITION_CONFIG } from "@/config/edition";

// Aviso de privacidade em linguagem simples (LGPD, art. 14, § 6º: o aviso para
// crianças e adolescentes deve ser claro e acessível). O texto segue as seções 9 e 10
// do Regulamento 2027.1. Não cita fornecedor nem país: os dados ficam em serviços de
// nuvem usados pela plataforma, sob responsabilidade da coordenação.

const AVISO_IMPA_URL = "https://impa.br/aviso-de-privacidade/";

const DADOS_COLETADOS: Array<{ momento: string; dados: string }> = [
  {
    momento: "Cadastro no site",
    dados:
      "nome, e-mail e senha. A senha não fica guardada do jeito que você digita: ela é embaralhada por criptografia, e ninguém, nem a equipe do projeto, consegue vê-la.",
  },
  {
    momento: "Inscrição no processo seletivo",
    dados:
      "município e bairro onde você mora, se pode vir aos sábados, dados escolares (nome da escola, tipo de escola e ano em que você estuda), data de nascimento, cursos escolhidos e, para quem é menor de idade, nome e e-mail do responsável. Se você quiser informar, também conquistas acadêmicas e instituição parceira. Ficam guardadas ainda as respostas e a nota da prova online.",
  },
  {
    momento: "Matrícula",
    dados:
      "documento de identidade, comprovante de escolaridade e termo de autorização assinado, enviados em arquivo.",
  },
  {
    momento: "Aulas",
    dados:
      "frequência (presenças e faltas), notas dos testes e das provas, suas respostas nas atividades feitas pelo site e o que você escreve no fórum de dúvidas da turma. Se você marca a presença pelo celular, guardamos o tipo do aparelho e uma chave que só serve para reconhecê-lo neste site. A sua digital, o seu rosto e a senha da tela não saem do celular.",
  },
];

const FINALIDADES = [
  {
    titulo: "Seleção",
    texto:
      "Conferir quem pode se inscrever, aplicar e corrigir a prova e montar as turmas.",
  },
  {
    titulo: "Alcance do projeto",
    texto:
      "Contar quantos alunos vêm de cada município e bairro, para decidir onde divulgar o projeto. Depois que as aulas começam, a página inicial mostra esse resultado em um mapa, sem nomes nem endereços.",
  },
  {
    titulo: "Matrícula",
    texto:
      "Confirmar a identidade e a escolaridade e registrar a autorização dos responsáveis.",
  },
  {
    titulo: "Acompanhamento",
    texto:
      "Registrar frequência e notas para que a equipe acompanhe o seu progresso nas aulas, corrigir as atividades e responder às dúvidas da turma.",
  },
  {
    titulo: "Certificado de participação",
    texto:
      "Conferir sua participação nas aulas para emitir o certificado e incluir a nota média se você pedir.",
  },
];

const DIREITOS = [
  "saber se o projeto tem dados seus e quais são;",
  "pedir uma cópia dos seus dados;",
  "corrigir dado errado ou desatualizado;",
  "pedir o apagamento de dados que não precisam mais ser guardados;",
  "pedir informações sobre com quem os dados são compartilhados;",
  "retirar a autorização de uso de imagem, quando for o caso.",
];

const TOPICOS = {
  quem: "Quem cuida dos seus dados",
  dados: "Quais dados coletamos",
  "para-que": "Para que usamos",
  "quem-acessa": "Quem pode ver",
  prazo: "Por quanto tempo guardamos",
  imagem: "Fotos e vídeos",
  direitos: "Seus direitos e como pedir",
};

function Topico({
  id,
  children,
}: {
  id: keyof typeof TOPICOS;
  children: ReactNode;
}) {
  return (
    <section>
      <h2
        id={`privacidade-${id}`}
        tabIndex={-1}
        className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold sm:text-3xl"
      >
        {TOPICOS[id]}
      </h2>
      {children}
    </section>
  );
}

export default function PrivacyNotice() {
  return (
    <article
      aria-labelledby="titulo-privacidade"
      className="px-4 pb-16 pt-10 sm:px-6 lg:px-12 lg:pb-24 lg:pt-14"
    >
      <div className="mx-auto max-w-pagina">
        <Friso variante={1} />
        <h1
          id="titulo-privacidade"
          className="mt-6 font-display text-4xl font-semibold leading-[1.06] tracking-tight text-text sm:text-6xl"
        >
          Privacidade e dados pessoais
        </h1>
        <p className="mt-6 max-w-3xl text-lg leading-relaxed text-text">
          Para participar do Projeto Axioma, precisamos de alguns dados seus. Esta
          página explica, de forma simples, quais são, para que servem, quem pode
          vê-los e por quanto tempo ficam guardados. Se você é menor de idade, peça
          a um responsável para ler junto com você: os dados de adolescentes são
          tratados sempre no melhor interesse deles, como manda a Lei Geral de
          Proteção de Dados (LGPD, Lei nº 13.709/2018).
        </p>

        <div className="mt-9 grid items-start gap-10 lg:mt-12 lg:grid-cols-[minmax(0,48rem)_minmax(16rem,1fr)] lg:gap-16">
          <nav
            aria-label="Neste aviso"
            className="rounded-tr-[2rem] bg-background px-5 py-4 lg:top-24 lg:col-start-2 lg:px-7 lg:py-6 lg:[@media(min-height:38rem)]:sticky"
          >
            <p className="font-display text-xl font-semibold">Neste aviso</p>
            <ul className="mt-2 grid gap-x-4 sm:grid-cols-2 lg:grid-cols-1">
              {Object.entries(TOPICOS).map(([id, titulo]) => (
                <li key={id}>
                  <a
                    className="link-texto inline-flex min-h-11 items-center"
                    href={`#privacidade-${id}`}
                  >
                    {titulo}
                  </a>
                </li>
              ))}
            </ul>
          </nav>

          <div className="min-w-0 max-w-3xl space-y-10 lg:col-start-1 lg:row-start-1">
            <Topico id="quem">
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Quem decide como os dados são usados é o{" "}
                <strong className="font-semibold">Projeto Axioma</strong>, projeto
                de extensão do{" "}
                <a
                  href={EDITION_CONFIG.impaTechUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="link-texto"
                >
                  IMPA Tech
                </a>
                , com a{" "}
                <strong className="font-semibold">
                  Coordenação de Internacionalização e Extensão (CIE)
                </strong>
                . Os dados são organizados e guardados pela CIE em serviços de
                nuvem usados pela plataforma, sob responsabilidade da coordenação
                do projeto.
              </p>
            </Topico>

            <Topico id="dados">
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Pedimos só o que é necessário para cada etapa:
              </p>
              <dl className="mt-4 space-y-4">
                {DADOS_COLETADOS.map((item) => (
                  <div
                    key={item.momento}
                    className="border-l-2 border-primary pl-4"
                  >
                    <dt className="font-display text-lg font-semibold text-text">
                      {item.momento}
                    </dt>
                    <dd className="mt-1 text-[1.0625rem] leading-relaxed text-text">
                      {item.dados}
                    </dd>
                  </div>
                ))}
              </dl>
            </Topico>

            <Topico id="para-que">
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Usamos os dados só para o que o projeto precisa fazer, e para mais
                nada:
              </p>
              <ul className="mt-4 space-y-3">
                {FINALIDADES.map((item) => (
                  <li
                    key={item.titulo}
                    className="text-[1.0625rem] leading-relaxed text-text"
                  >
                    <strong className="font-semibold">{item.titulo}.</strong>{" "}
                    {item.texto}
                  </li>
                ))}
              </ul>
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Os dados não são usados fora do projeto.
              </p>
            </Topico>

            <Topico id="quem-acessa">
              <ul className="mt-4 list-disc space-y-3 pl-5 text-[1.0625rem] leading-relaxed text-text marker:text-primary">
                <li>
                  Só a <strong className="font-semibold">coordenação</strong> do
                  projeto vê dados pessoais e documentos, como data de nascimento,
                  dados do responsável e o arquivo de identidade.
                </li>
                <li>
                  Os demais integrantes da equipe veem apenas o necessário para as
                  aulas, como a lista da turma, a frequência, as notas e as respostas
                  das atividades.
                </li>
                <li>
                  O que você escreve no fórum de dúvidas aparece, com o seu nome, para
                  os colegas da sua turma e para a equipe, que pode remover mensagens.
                  As suas respostas nas atividades e as suas notas não aparecem para os
                  colegas.
                </li>
                <li>
                  No blog, o nome de quem assina um texto é público. Quem é menor de
                  idade só assina com a autorização do responsável.
                </li>
                <li>
                  Não repassamos os dados a pessoas de fora da equipe do projeto.
                </li>
              </ul>
            </Topico>

            <Topico id="prazo">
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Os dados ficam guardados por{" "}
                <strong className="font-semibold">5 anos</strong>. Depois desse
                prazo, são apagados por completo.
              </p>
            </Topico>

            <Topico id="imagem">
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Fotos e vídeos das atividades podem ser usados na divulgação do
                Projeto Axioma, do IMPA e do IMPA Tech, inclusive no site e nas
                redes sociais do projeto, mas só com a autorização do termo
                entregue na matrícula (seção 10 do regulamento). A autorização vale
                enquanto durar o projeto, e você ou o seu responsável podem pedir,
                a qualquer momento, a retirada da sua imagem dos meios digitais do
                projeto.
              </p>
            </Topico>

            <Topico id="direitos">
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                A LGPD garante que você, ou o seu responsável legal se você é
                menor de idade, pode:
              </p>
              <ul className="mt-4 list-disc space-y-2 pl-5 text-[1.0625rem] leading-relaxed text-text marker:text-primary">
                {DIREITOS.map((direito) => (
                  <li key={direito}>{direito}</li>
                ))}
              </ul>
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Para fazer qualquer um desses pedidos, escreva para{" "}
                <a
                  href={`mailto:${EDITION_CONFIG.email}`}
                  className="link-texto break-all"
                >
                  {EDITION_CONFIG.email}
                </a>
                . Conte quem você é e o que quer pedir. Para proteger os seus
                dados, podemos pedir uma confirmação de que o pedido é seu ou do
                seu responsável.
              </p>
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                O IMPA também tem um encarregado de proteção de dados, que recebe
                dúvidas e pedidos sobre dados pessoais. O canal dele está no{" "}
                <a
                  href={AVISO_IMPA_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="link-texto"
                >
                  Aviso de Privacidade do IMPA
                </a>
                .
              </p>
            </Topico>

            <p className="border-t border-secondary/30 pt-5 text-base leading-relaxed text-text">
              Este aviso segue as seções 9 (Tratamento dos dados pessoais) e 10
              (Uso de imagem) do Regulamento do Projeto Axioma e pode ser
              atualizado quando o regulamento mudar.
            </p>
          </div>
        </div>
      </div>
    </article>
  );
}
