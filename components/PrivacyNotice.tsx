import Friso from "@/components/Friso";
import Reveal from "@/components/Reveal";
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
      "dados escolares (nome da escola, tipo de escola e ano em que você estuda), data de nascimento, cursos escolhidos e, para quem é menor de idade, nome e e-mail do responsável. Também ficam guardadas as respostas e a nota da prova on-line.",
  },
  {
    momento: "Matrícula",
    dados:
      "documento de identidade, comprovante de escolaridade e termo de autorização assinado, enviados em arquivo.",
  },
  {
    momento: "Aulas",
    dados:
      "frequência (presenças e faltas, inclusive o registro por QR Code) e notas dos testes e das provas.",
  },
];

const FINALIDADES = [
  {
    titulo: "Seleção",
    texto:
      "Conferir quem pode se inscrever, aplicar e corrigir a prova e montar as turmas.",
  },
  {
    titulo: "Matrícula",
    texto:
      "Confirmar a identidade e a escolaridade e registrar a autorização dos responsáveis.",
  },
  {
    titulo: "Acompanhamento",
    texto:
      "Registrar frequência e notas para que a equipe acompanhe o seu progresso nas aulas.",
  },
  {
    titulo: "Certificado",
    texto:
      "Emitir o certificado de participação, que depende de frequência de pelo menos 75% e, se você pedir, traz a nota média.",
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

export default function PrivacyNotice() {
  return (
    <section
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

        <div className="mt-12 max-w-3xl space-y-12">
          <Reveal>
            <section aria-labelledby="privacidade-quem">
              <h2
                id="privacidade-quem"
                className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold text-text sm:text-3xl"
              >
                Quem cuida dos seus dados
              </h2>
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
            </section>
          </Reveal>

          <Reveal>
            <section aria-labelledby="privacidade-dados">
              <h2
                id="privacidade-dados"
                className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold text-text sm:text-3xl"
              >
                Quais dados coletamos
              </h2>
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
            </section>
          </Reveal>

          <Reveal>
            <section aria-labelledby="privacidade-para-que">
              <h2
                id="privacidade-para-que"
                className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold text-text sm:text-3xl"
              >
                Para que usamos
              </h2>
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
            </section>
          </Reveal>

          <Reveal>
            <section aria-labelledby="privacidade-quem-acessa">
              <h2
                id="privacidade-quem-acessa"
                className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold text-text sm:text-3xl"
              >
                Quem pode ver
              </h2>
              <ul className="mt-4 list-disc space-y-3 pl-5 text-[1.0625rem] leading-relaxed text-text marker:text-primary">
                <li>
                  Só a <strong className="font-semibold">coordenação</strong> do
                  projeto vê dados pessoais e documentos, como data de nascimento,
                  dados do responsável e o arquivo de identidade.
                </li>
                <li>
                  Os demais integrantes da equipe veem apenas o necessário para as
                  aulas, como a lista da turma, a frequência e as notas.
                </li>
                <li>
                  Não repassamos os dados a pessoas de fora da equipe do projeto.
                </li>
              </ul>
            </section>
          </Reveal>

          <Reveal>
            <section aria-labelledby="privacidade-prazo">
              <h2
                id="privacidade-prazo"
                className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold text-text sm:text-3xl"
              >
                Por quanto tempo guardamos
              </h2>
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Os dados ficam guardados por{" "}
                <strong className="font-semibold">5 anos</strong>. Depois desse
                prazo, são apagados por completo.
              </p>
            </section>
          </Reveal>

          <Reveal>
            <section aria-labelledby="privacidade-imagem">
              <h2
                id="privacidade-imagem"
                className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold text-text sm:text-3xl"
              >
                Fotos e vídeos
              </h2>
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-text">
                Fotos e vídeos das atividades podem ser usados na divulgação do
                Projeto Axioma, do IMPA e do IMPA Tech, inclusive no site e nas
                redes sociais do projeto, mas só com a autorização do termo
                entregue na matrícula (seção 10 do regulamento). A autorização vale
                enquanto durar o projeto, e você ou o seu responsável podem pedir,
                a qualquer momento, a retirada da sua imagem dos meios digitais do
                projeto.
              </p>
            </section>
          </Reveal>

          <Reveal>
            <section aria-labelledby="privacidade-direitos">
              <h2
                id="privacidade-direitos"
                className="border-t-2 border-secondary pt-5 font-display text-2xl font-semibold text-text sm:text-3xl"
              >
                Seus direitos e como pedir
              </h2>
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
            </section>
          </Reveal>

          <Reveal>
            <p className="border-t border-secondary/30 pt-5 text-base leading-relaxed text-text">
              Este aviso segue as seções 9 (Tratamento dos dados pessoais) e 10
              (Uso de imagem) do Regulamento do Projeto Axioma e pode ser
              atualizado quando o regulamento mudar.
            </p>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
