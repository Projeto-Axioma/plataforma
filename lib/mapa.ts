import type { OriginPlace, OriginRange, OriginRegion } from "@/lib/api";

/*
 * Contas do mapa "De onde vêm os alunos" (components/mapa). No chão, tudo é em quilômetros a
 * partir do IMPA Tech; na tela, em centésimos da largura do quadro (`cqw`), para o desenho
 * ser o mesmo no celular e no computador.
 */

export const REGIOES: Record<OriginRegion, string> = {
  centro: "Região central",
  "zona-sul": "Zona Sul",
  "zona-norte": "Zona Norte",
  "zona-sudoeste": "Zona Sudoeste",
  "zona-oeste": "Zona Oeste",
  baixada: "Baixada Fluminense",
  leste: "Leste Fluminense",
  interior: "Interior do estado",
};

export const FAIXAS: Record<OriginRange, string> = {
  "6+": "6 ou mais",
  "3-5": "3 a 5",
  "1-2": "1 ou 2",
};

export const ORDEM_DAS_FAIXAS: OriginRange[] = ["6+", "3-5", "1-2"];

/** "29 bairros do Rio e de 6 outros municípios", com o singular e o zero no lugar certo. */
export function lugaresPorExtenso(bairros: number, municipios: number): string {
  const doRio = `${bairros} ${bairros === 1 ? "bairro" : "bairros"} do Rio`;
  if (municipios === 0) return doRio;
  if (bairros === 0) {
    return `${municipios} ${municipios === 1 ? "município" : "municípios"} do estado`;
  }
  return `${doRio} e de ${municipios === 1 ? "outro município" : `${municipios} outros municípios`}`;
}

/** Os contornos são gravados em números inteiros: cada unidade vale 20 m. */
export const UNIDADE_KM = 0.02;

/** Diâmetro do círculo de cada faixa, em cqw. */
export const DIAMETRO: Record<OriginRange, number> = {
  "6+": 5.4,
  "3-5": 4,
  "1-2": 2.8,
};

/** Recorte do mapa, em quilômetros, sempre na proporção de 4 por 3. */
export interface Quadro {
  x: number;
  y: number;
  largura: number;
}

/** O estado inteiro, para quem vem do interior. */
const ESTADO: Quadro = { x: -182, y: -246, largura: 420 };

interface Ponto {
  x: number;
  y: number;
}

/** O menor recorte que mostra todos os pontos, com folga para os círculos da borda. */
function enquadra(pontos: Ponto[], larguraMinima: number): Quadro {
  const xs = pontos.map((p) => p.x);
  const ys = pontos.map((p) => p.y);
  const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  const [y0, y1] = [Math.min(...ys), Math.max(...ys)];
  const largura = Math.max(larguraMinima, (x1 - x0) * 1.2, ((y1 - y0) * 1.3 * 4) / 3);
  return {
    x: (x0 + x1 - largura) / 2,
    y: (y0 + y1 - largura * 0.75) / 2,
    largura,
  };
}

/**
 * O quadro de uma região ou, sem região, o de todas menos o interior, que é longe demais. O
 * IMPA Tech aparece sempre, porque é dele que se conta a distância.
 */
export function quadroDa(regiao: OriginRegion | null, lugares: OriginPlace[]): Quadro {
  if (regiao === "interior") return ESTADO;
  const mostrados = lugares.filter((lugar) =>
    regiao ? lugar.region === regiao : lugar.region !== "interior",
  );
  return enquadra([{ x: 0, y: 0 }, ...mostrados], regiao ? 18 : 56);
}

/** Distância até o IMPA Tech, em linha reta. O bairro do próprio campus fica a 1 km. */
export function distanciaEmKm({ x, y }: Ponto): number {
  return Math.max(1, Math.round(Math.sqrt(x * x + y * y)));
}

/** Posição de um ponto do chão no quadro, em cqw. */
export function noQuadro(ponto: Ponto, quadro: Quadro): Ponto {
  const escala = 100 / quadro.largura;
  return { x: (ponto.x - quadro.x) * escala, y: (ponto.y - quadro.y) * escala };
}

/**
 * Lugar longe demais para caber no quadro: fica na borda, na direção dele, e a moldura corta
 * o círculo ao meio. Desvia do canto arredondado, no alto à direita.
 */
function naBorda(ponto: Ponto, campus: Ponto): Ponto {
  const dx = ponto.x - campus.x || 0.01;
  const dy = ponto.y - campus.y || 0.01;
  const passo = Math.min(
    (dx > 0 ? 100 - campus.x : campus.x) / Math.abs(dx),
    (dy > 0 ? 75 - campus.y : campus.y) / Math.abs(dy),
  );
  const x = campus.x + dx * passo;
  const y = campus.y + dy * passo;
  const { x: maxX, y: minY } = CANTO;
  if (x > maxX && y < minY) return x - maxX > minY - y ? { x: 100, y: minY } : { x: maxX, y: 0 };
  return { x, y };
}

/** O arredondado do alto à direita, no celular, começa aqui. */
const CANTO: Ponto = { x: 82, y: 18 };

/** Um círculo do mapa, com o lugar para onde a mola o puxa. */
interface Circulo {
  centro: Ponto;
  alvo: Ponto;
  raio: number;
  /** Marca um lugar de fora do quadro. */
  deFora: boolean;
}

/** Mantém o círculo dentro do quadro. O que marca um lugar de fora só desliza pela borda. */
function prende({ centro, alvo, raio, deFora }: Circulo) {
  const folga = deFora ? 0 : raio;
  centro.x = Math.min(100 - folga, Math.max(folga, centro.x));
  centro.y = Math.min(75 - folga, Math.max(folga, centro.y));
  if (!deFora) return;
  const emCimaOuEmbaixo = alvo.y < 0.01 || alvo.y > 74.99;
  if (emCimaOuEmbaixo) centro.y = alvo.y;
  else centro.x = alvo.x;
  if (centro.x <= CANTO.x || centro.y >= CANTO.y) return;
  if (emCimaOuEmbaixo) centro.x = CANTO.x;
  else centro.y = CANTO.y;
}

/** De que lado do alfinete o nome cabe sem ficar debaixo de um círculo. A legenda o repete. */
export function ladoDoNome(quadro: Quadro, centros: Ponto[]): "direita" | "esquerda" | null {
  const campus = noQuadro({ x: 0, y: 0 }, quadro);
  const livre = (sentido: 1 | -1) =>
    campus.x + sentido * 13 > 1 && campus.x + sentido * 13 < 99 &&
    centros.every(({ x, y }) => {
      const distancia = (x - campus.x) * sentido;
      return distancia < 0 || distancia > 14 || Math.abs(y - (campus.y - 5.6)) > 3;
    });
  if (livre(1)) return "direita";
  return livre(-1) ? "esquerda" : null;
}

/** O alfinete do IMPA Tech ocupa este círculo, logo acima do ponto que ele marca. */
const ALFINETE = { subida: 3.1, raio: 2.7 };

/**
 * Centro de cada círculo no quadro. Bairros vizinhos ficariam um por cima do outro: aqui eles
 * se afastam só o bastante para todos aparecerem, presos ao próprio lugar por uma mola fraca.
 * Com uma região escolhida, só os círculos dela se afastam; os outros viram pano de fundo.
 */
export function espalha(
  lugares: OriginPlace[],
  quadro: Quadro,
  regiao: OriginRegion | null,
): Ponto[] {
  const campus = noQuadro({ x: 0, y: 0 }, quadro);
  const deFora = (lugar: OriginPlace) => !regiao && lugar.region === "interior";
  const centros = lugares.map((lugar) => {
    const ponto = noQuadro(lugar, quadro);
    return deFora(lugar) ? naBorda(ponto, campus) : ponto;
  });
  const emCena = lugares.flatMap((lugar, i): Circulo[] =>
    !regiao || lugar.region === regiao
      ? [{
          centro: centros[i],
          alvo: { ...centros[i] },
          raio: DIAMETRO[lugar.students] / 2,
          deFora: deFora(lugar),
        }]
      : [],
  );
  const alfinete = { x: campus.x, y: campus.y - ALFINETE.subida };

  /** Tira `b` de cima de `a`; se `a` pode andar, cada um cede metade. */
  function separa(a: Ponto, b: Ponto, distanciaMinima: number, aAnda: boolean) {
    // Dois pontos no mesmo lugar: qualquer direção serve, desde que seja sempre a mesma.
    const dx = b.x - a.x || 0.01;
    const dy = b.y - a.y || 0.01;
    const distancia = Math.sqrt(dx * dx + dy * dy);
    const falta = distanciaMinima - distancia;
    if (falta <= 0) return;
    const passo = aAnda ? falta / 2 : falta;
    b.x += (dx / distancia) * passo;
    b.y += (dy / distancia) * passo;
    if (!aAnda) return;
    a.x -= (dx / distancia) * passo;
    a.y -= (dy / distancia) * passo;
  }

  for (let volta = 0; volta < 120; volta += 1) {
    emCena.forEach(({ centro, alvo, raio }, i) => {
      // As últimas voltas só separam, para a mola não deixar sobra de sobreposição.
      if (volta < 70) {
        centro.x += (alvo.x - centro.x) * 0.06;
        centro.y += (alvo.y - centro.y) * 0.06;
      }
      for (const outro of emCena.slice(i + 1)) {
        separa(centro, outro.centro, raio + outro.raio + 0.25, true);
      }
      separa(alfinete, centro, ALFINETE.raio + raio, false);
    });
    emCena.forEach(prende);
  }
  return centros;
}

/** O círculo mais perto do ponteiro, se houver algum ao alcance. */
export function maisPerto(ponteiro: Ponto, centros: Ponto[], alcance: number): number | null {
  let escolhido: number | null = null;
  let menor = alcance;
  centros.forEach((centro, i) => {
    const distancia = Math.sqrt((centro.x - ponteiro.x) ** 2 + (centro.y - ponteiro.y) ** 2);
    if (distancia < menor) {
      menor = distancia;
      escolhido = i;
    }
  });
  return escolhido;
}
