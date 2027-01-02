/*
 * Três figuras feitas com as peças do logo. Cada uma é uma peça repetida em quatro giros de
 * 90° em torno do centro. São diferentes, mas têm as mesmas simetrias, as do quadrado: quatro
 * giros e quatro reflexões. Em teoria de grupos, esse conjunto se chama D₄. É um exemplo do
 * que a frase diz.
 * Cada figura é um SVG só, para as quatro peças caírem no mesmo pixel e a simetria ser exata.
 */
const FIGURAS = [
  { id: "circulos", cor: "text-secondary", peca: "M24 0A24 24 0 1 1 24 48A24 24 0 1 1 24 0Z" },
  { id: "flor", cor: "text-fisica", peca: "M0 0A50 50 0 0 1 50 50A50 50 0 0 1 0 0Z" },
  { id: "cantos", cor: "text-computacao", peca: "M0 0H50A50 50 0 0 1 0 50Z" },
];

const GIROS = [0, 90, 180, 270];

/**
 * A frase é de "L'avenir des mathématiques", palestra de Poincaré no congresso de Roma, em
 * 1908, que também saiu em "Science et méthode": "la Mathématique est l'art de donner le même
 * nom à des choses différentes". A tradução é nossa.
 */
export default function Frase() {
  return (
    <section id="frase" className="bg-alternative px-4 py-14 sm:px-6 lg:px-12 lg:py-20">
      <div className="mx-auto grid max-w-pagina items-center gap-11 lg:grid-cols-[1.25fr_1fr] lg:gap-20">
        <figure>
          <blockquote>
            <p className="text-balance font-display text-[clamp(2rem,8.6vw,2.625rem)] font-semibold leading-[1.08] tracking-tight lg:text-[clamp(2.75rem,4.1vw,3.5rem)]">
              A matemática é a arte de dar o mesmo nome a coisas diferentes.
            </p>
          </blockquote>
          <figcaption className="mt-5 text-[1.0625rem]">Henri Poincaré, 1908</figcaption>
        </figure>

        <figure>
          <div
            role="img"
            aria-label="Três desenhos feitos com as peças do logo: quatro círculos, uma flor de quatro pétalas e um quadrado com uma estrela de quatro pontas no meio."
            className="flex max-w-[31rem] gap-6 sm:gap-7"
          >
            {FIGURAS.map(({ id, cor, peca }) => (
              <svg
                key={id}
                aria-hidden="true"
                focusable="false"
                viewBox="0 0 100 100"
                fill="currentColor"
                className={`min-w-0 flex-1 overflow-visible ${cor}`}
              >
                {GIROS.map((giro) => (
                  <path key={giro} d={peca} transform={`rotate(${giro} 50 50)`} />
                ))}
              </svg>
            ))}
          </div>
          <figcaption className="mt-5 max-w-[31rem] text-base leading-normal">
            Em teoria de grupos, as simetrias dos três têm o mesmo nome:{" "}
            <span className="whitespace-nowrap">
              D<sub className="relative top-[0.25em] align-baseline text-[0.7em] leading-none">4</sub>.
            </span>
          </figcaption>
        </figure>
      </div>
    </section>
  );
}
