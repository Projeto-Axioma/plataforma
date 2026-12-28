import type { CSSProperties } from "react";
import contornos from "@/data/mapa-rj.svg";
import { UNIDADE_KM } from "@/lib/mapa";

function contorno(id: string): string {
  return `${contornos.src}#${id}`;
}

function Regioes({ ids }: { ids: string[] }) {
  return ids.map((id) => (
    <use
      key={id}
      href={contorno(id)}
      className="mapa-regiao"
      style={{ opacity: `var(--acesa-${id}, 0)` } as CSSProperties}
    />
  ));
}

/**
 * Contornos do estado e da cidade, sem dado de aluno nenhum. Ficam em um arquivo à parte,
 * que o navegador guarda, para não pesar na página. O recorte vem de `--mapa-x`,
 * `--mapa-y` e `--mapa-escala`, e a região acesa, de `--acesa-*`.
 */
export default function BaseDoMapa() {
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 100 75"
      className="absolute inset-0 size-full"
    >
      <g className="mapa-chao">
        <g transform={`scale(${UNIDADE_KM})`} strokeLinejoin="round">
          <use href={contorno("vizinhos")} className="mapa-vizinhos" />
          <use href={contorno("estado")} className="mapa-estado" />
          <Regioes ids={["baixada", "leste"]} />
          {/* A cidade vem por cima e apara a borda dos municípios vizinhos. */}
          <use href={contorno("rio")} className="fill-surface" />
          <Regioes
            ids={["centro", "zona-sul", "zona-norte", "zona-sudoeste", "zona-oeste"]}
          />
          <use href={contorno("divisas-municipios")} className="mapa-divisa" />
          <use href={contorno("divisas-bairros")} className="mapa-divisa" />
        </g>
      </g>
    </svg>
  );
}
