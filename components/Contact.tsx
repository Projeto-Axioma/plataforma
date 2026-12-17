import { EDITION_CONFIG } from "@/config/edition";

export default function Contact() {
  return (
    <section
      id="contato"
      className="bg-background px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mx-auto max-w-6xl">
        <div className="max-w-2xl">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            07 / Contato e localização
          </p>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Fale com a equipe do Axioma
          </h2>
          <p className="mt-3 text-base leading-relaxed text-text/80">
            Dúvidas sobre o {EDITION_CONFIG.editionLabel}, processo seletivo ou
            parcerias escolares podem ser enviadas diretamente à coordenação.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="flex flex-col justify-between rounded-2xl bg-secondary p-6 text-white shadow-sm sm:p-8">
            <div>
              <h3 className="font-display text-2xl font-bold text-white">
                Dúvidas sobre o projeto
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-white/85 sm:text-base">
                Questões sobre o edital, participação de estudantes ou
                funcionamento das aulas presenciais são respondidas pelo e-mail
                da coordenação de extensão do IMPA Tech:
              </p>
            </div>

            <div className="mt-6 border-t border-white/15 pt-5">
              <a
                href={`mailto:${EDITION_CONFIG.email}`}
                className="break-all font-mono text-base font-semibold text-alternative underline decoration-primary decoration-2 underline-offset-4 transition-colors hover:text-white"
              >
                {EDITION_CONFIG.email}
              </a>
            </div>
          </div>

          <div className="flex flex-col justify-between rounded-2xl border border-secondary/20 bg-surface p-6 shadow-sm sm:p-8">
            <div>
              <h3 className="font-display text-2xl font-bold text-secondary">
                Localização
              </h3>
              <address className="mt-3 not-italic text-base leading-relaxed text-text/85">
                <strong className="font-semibold text-secondary">
                  {EDITION_CONFIG.location.institution} —{" "}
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

            <div className="mt-6 border-t border-secondary/10 pt-5">
              <a
                href={EDITION_CONFIG.location.mapsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 text-sm font-semibold text-secondary underline decoration-primary decoration-2 underline-offset-4 transition-colors hover:text-primary"
              >
                Ver endereço no mapa
                <span aria-hidden="true">↗</span>
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
