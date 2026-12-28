"use client";

import {
  useMemo,
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
} from "react";
import Peca from "@/components/Peca";
import type { OriginRegion, StudentOrigins } from "@/lib/api";
import {
  DIAMETRO,
  FAIXAS,
  ORDEM_DAS_FAIXAS,
  REGIOES,
  distanciaEmKm,
  espalha,
  ladoDoNome,
  maisPerto,
  noQuadro,
  quadroDa,
} from "@/lib/mapa";

interface MapaDosAlunosProps {
  origens: StudentOrigins;
  /** Os contornos (`BaseDoMapa`), prontos do servidor. */
  children: ReactNode;
}

function emCqw({ x, y }: { x: number; y: number }): string {
  return `${x.toFixed(2)}cqw ${y.toFixed(2)}cqw`;
}

/** Mapa e lista andam juntos: escolher uma região na lista aproxima o mapa dela. */
export default function MapaDosAlunos({ origens, children }: MapaDosAlunosProps) {
  const [regiao, setRegiao] = useState<OriginRegion | null>(null);
  const [apontado, setApontado] = useState<number | null>(null);

  const lugares = origens.places;
  const quadro = useMemo(() => quadroDa(regiao, lugares), [regiao, lugares]);
  const centros = useMemo(
    () => espalha(lugares, quadro, regiao),
    [lugares, quadro, regiao],
  );
  const campus = noQuadro({ x: 0, y: 0 }, quadro);
  const lado = ladoDoNome(quadro, centros);
  const escala = 100 / quadro.largura;
  const maior = Math.max(...origens.regions.map((r) => r.students ?? 2));

  function escolhe(nova: OriginRegion | null) {
    setRegiao(nova);
    setApontado(null);
  }

  function lugarSobOPonteiro(evento: PointerEvent<HTMLDivElement>) {
    const { left, top, width } = evento.currentTarget.getBoundingClientRect();
    const cqw = 100 / width;
    return maisPerto(
      { x: (evento.clientX - left) * cqw, y: (evento.clientY - top) * cqw },
      centros,
      // Pelo menos 24 px de raio, para o dedo acertar no celular.
      Math.max(4, 24 * cqw),
    );
  }

  function aoClicar(evento: PointerEvent<HTMLDivElement>) {
    if (evento.button !== 0) return;
    const indice = lugarSobOPonteiro(evento);
    setRegiao(indice === null ? null : lugares[indice].region);
    setApontado(indice);
  }

  return (
    <figure className="mapa-figura">
      <div className="mapa-coluna">
        <div
          role="img"
          aria-label="Mapa com um círculo em cada bairro ou município de onde vem algum aluno. Os mesmos lugares estão na lista de regiões."
          onPointerMove={(evento) =>
            evento.pointerType === "mouse" &&
            setApontado(lugarSobOPonteiro(evento))
          }
          onPointerLeave={(evento) =>
            evento.pointerType === "mouse" && setApontado(null)
          }
          onPointerUp={aoClicar}
          className="mapa"
          style={
            {
              "--mapa-x": `${-quadro.x * escala}px`,
              "--mapa-y": `${-quadro.y * escala}px`,
              "--mapa-escala": escala,
              ...(regiao && { [`--acesa-${regiao}`]: 1 }),
            } as CSSProperties
          }
        >
          {children}

          <span
            className="mapa-alfinete"
            style={{ translate: emCqw(campus) }}
          >
            <Peca forma="gota" className="size-full rotate-135 text-fisica" />
            {lado && (
              <span className="mapa-campus" data-lado={lado}>
                IMPA Tech
              </span>
            )}
          </span>

          {lugares.map((lugar, i) => (
            <span
              key={lugar.name}
              className="mapa-aluno"
              data-fundo={
                regiao && lugar.region !== regiao
                  ? regiao === "interior" ? "oculto" : "apagado"
                  : undefined
              }
              data-apontado={i === apontado ? "" : undefined}
              style={{
                width: `${DIAMETRO[lugar.students]}cqw`,
                translate: emCqw(centros[i]),
              }}
            >
              {i === apontado && (
                <span
                  className="mapa-dica"
                  data-abaixo={centros[i].y < 20 ? "" : undefined}
                  // Perto da borda esquerda a dica abre para a direita, e vice-versa.
                  style={{ "--recuo": `${-centros[i].x}%` } as CSSProperties}
                >
                  <strong className="block font-display text-base font-semibold leading-tight">
                    {lugar.name}
                  </strong>
                  {FAIXAS[lugar.students]} alunos, a {distanciaEmKm(lugar)} km
                </span>
              )}
            </span>
          ))}
        </div>

        <p className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2.5 text-sm sm:gap-x-6 sm:text-[0.9375rem]">
          {ORDEM_DAS_FAIXAS.toReversed().map((faixa) => (
            <span key={faixa} className="flex items-center gap-2">
              <span
                aria-hidden="true"
                className="mapa-legenda"
                style={{ width: `${DIAMETRO[faixa]}cqw` }}
              />
              {FAIXAS[faixa]}
              {faixa === "6+" && " alunos"}
            </span>
          ))}
          <span className="flex items-center gap-1.5">
            <Peca forma="gota" className="size-3.5 rotate-135 text-fisica" />
            IMPA Tech
          </span>
        </p>
      </div>

      <div className="mapa-lista">
        <h3 className="font-display text-xl font-semibold">Alunos por região</h3>
        <p className="flex justify-between gap-4 text-[0.9375rem] text-secondary">
          Escolha uma para ver os lugares.
          {regiao && (
            <button
              type="button"
              onClick={(evento) => {
                // Este botão some; o foco volta para a região que estava aberta.
                evento.currentTarget
                  .closest(".mapa-lista")
                  ?.querySelector<HTMLButtonElement>("[aria-expanded=true]")
                  ?.focus({ preventScroll: true });
                escolhe(null);
              }}
              className="link-texto -my-1 shrink-0 py-1"
            >
              Ver todas
            </button>
          )}
        </p>
        <ul>
          {origens.regions.map(({ region, students }) => {
            const aberta = region === regiao;
            return (
              <li key={region}>
                <button
                  type="button"
                  aria-expanded={aberta}
                  aria-controls={`lugares-${region}`}
                  onClick={(evento) => {
                    const botao = evento.currentTarget;
                    escolhe(aberta ? null : region);
                    // A lista que fecha acima dele pode empurrar o botão para fora da tela.
                    requestAnimationFrame(() =>
                      botao.scrollIntoView({ block: "nearest" }),
                    );
                  }}
                  className="group block w-full pt-3 text-left"
                >
                  <span className="flex items-baseline justify-between gap-4 font-display text-lg font-medium leading-tight">
                    <span className="flex items-center gap-2.5 underline-offset-4 group-hover:underline">
                      <Peca
                        forma="quarto"
                        className={`mapa-marca size-3.5 shrink-0 text-primary ${aberta ? "rotate-90" : ""}`}
                      />
                      {REGIOES[region]}
                    </span>
                    <span className="tabular-nums">
                      {students ?? FAIXAS["1-2"]}
                      <span className="sr-only"> alunos</span>
                    </span>
                  </span>
                  <span aria-hidden="true" className="mapa-trilho">
                    <span
                      className="mapa-barra"
                      data-aberta={aberta ? "" : undefined}
                      style={{ width: `${((students ?? 1.5) / maior) * 100}%` }}
                    />
                  </span>
                </button>
                <dl
                  id={`lugares-${region}`}
                  className="mapa-lugares"
                  data-aberta={aberta ? "" : undefined}
                >
                  {ORDEM_DAS_FAIXAS.map((faixa) => {
                    const nomes = lugares.flatMap(({ name, ...item }, i) =>
                      item.region === region && item.students === faixa
                        ? [{ name, i }]
                        : [],
                    );
                    if (!nomes.length) return null;
                    return (
                      <div key={faixa} className="flex gap-3">
                        <dt className="w-18 shrink-0 py-1 text-secondary">
                          {FAIXAS[faixa]}
                        </dt>
                        <dd className="flex flex-wrap gap-x-3">
                          {nomes.map(({ name, i }) => (
                            <button
                              key={name}
                              type="button"
                              onPointerEnter={() => setApontado(i)}
                              onPointerLeave={() => setApontado(null)}
                              onFocus={() => setApontado(i)}
                              onBlur={() => setApontado(null)}
                              onClick={() => setApontado(i)}
                              className="py-1 text-left underline decoration-secondary/35 underline-offset-4 hover:decoration-2"
                            >
                              {name}
                            </button>
                          ))}
                        </dd>
                      </div>
                    );
                  })}
                </dl>
              </li>
            );
          })}
        </ul>
      </div>

      <figcaption className="mapa-nota text-sm leading-normal text-text/80">
        Cada círculo marca um bairro ou município, nunca um endereço. As
        distâncias são em linha reta. Limites do IBGE e do Data.Rio (ODbL).
      </figcaption>
    </figure>
  );
}
