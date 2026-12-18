import Friso from "@/components/Friso";
import { EDITION_CONFIG } from "@/config/edition";

export default function Contact() {
  return (
    <section id="contato" className="px-4 pb-16 pt-10 sm:px-6 lg:px-12 lg:pb-24 lg:pt-14">
      <div className="mx-auto max-w-pagina">
        <Friso variante={2} />
        <h1 className="mt-6 font-display text-4xl font-semibold leading-[1.06] tracking-tight text-text sm:text-6xl">
          Fale com a equipe do Axioma
        </h1>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
          Dúvidas sobre o {EDITION_CONFIG.editionLabel}, processo seletivo ou
          parcerias escolares podem ser enviadas diretamente à coordenação.
        </p>

        <div className="mt-12 grid grid-cols-1 gap-10 md:grid-cols-2 md:gap-8">
          <div className="painel-escuro flex flex-col justify-between p-8 sm:p-10">
            <div>
              <h2 className="font-display text-3xl font-semibold leading-tight text-white">
                Dúvidas sobre o projeto
              </h2>
              <p className="mt-4 text-[1.0625rem] leading-relaxed text-white">
                Questões sobre o edital, participação de estudantes ou
                funcionamento das aulas presenciais são respondidas pelo e-mail
                da coordenação de extensão do IMPA Tech:
              </p>
            </div>

            <a
              href={`mailto:${EDITION_CONFIG.email}`}
              className="mt-8 break-all font-display text-xl font-medium text-alternative underline decoration-2 underline-offset-4 transition-colors hover:text-white sm:text-2xl"
            >
              {EDITION_CONFIG.email}
            </a>
          </div>

          <div className="flex flex-col justify-between border-t-2 border-secondary pt-7">
            <div>
              <h2 className="font-display text-3xl font-semibold leading-tight text-text">
                Localização
              </h2>
              <address className="mt-4 text-[1.0625rem] not-italic leading-relaxed text-text">
                <strong className="font-semibold">
                  {EDITION_CONFIG.location.institution},{" "}
                  {EDITION_CONFIG.location.campus}
                </strong>
                <br />
                {EDITION_CONFIG.location.street}
                <br />
                {EDITION_CONFIG.location.neighborhood}
                <br />
                {EDITION_CONFIG.location.cityState}
              </address>
            </div>

            <div className="mt-8">
              <a
                href={EDITION_CONFIG.location.mapsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="botao botao-contorno"
              >
                Ver endereço no mapa
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
