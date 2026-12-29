import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { BAIRROS_DO_RIO, MUNICIPIOS_METROPOLITANOS } from "../../data/localidades.ts";
import {
  DIAMETRO,
  REGIOES,
  distanciaEmKm,
  espalha,
  ladoDoNome,
  lugaresPorExtenso,
  noQuadro,
  quadroDa,
} from "../../lib/mapa.ts";

const le = (caminho) => readFileSync(new URL(`../../${caminho}`, import.meta.url), "utf8");
const lugares = JSON.parse(le("api/app/data/lugares.json"));
const TODOS = [...lugares.bairros_do_rio, ...lugares.municipios].map(
  ({ nome, regiao, x, y }) => ({ name: nome, region: regiao, x, y }),
);
const VISTAS = [null, ...Object.keys(REGIOES)];

/** Sorteio repetível, para uma falha poder ser refeita. */
function sorteio(semente) {
  return () => {
    semente = (semente * 1103515245 + 12345) % 2147483648;
    return semente / 2147483648;
  };
}

/** Turmas de 5 a 45 lugares, com mais bairros que municípios, como na inscrição. */
function* turmas(quantas) {
  const acaso = sorteio(2027);
  const faixas = Object.keys(DIAMETRO);
  for (let n = 0; n < quantas; n += 1) {
    const tamanho = 5 + Math.floor(acaso() * 41);
    const nomes = new Set();
    while (nomes.size < tamanho) {
      const lista = acaso() < 0.75 ? lugares.bairros_do_rio : lugares.municipios;
      nomes.add(lista[Math.floor(acaso() * lista.length)].nome);
    }
    yield TODOS.filter((lugar) => nomes.has(lugar.name)).map((lugar) => ({
      ...lugar,
      students: faixas[Math.floor(acaso() ** 2 * faixas.length)],
    }));
  }
}

test("os nomes que o formulário sugere existem no mapa", () => {
  const nomes = new Set(TODOS.map((lugar) => lugar.name));
  const outros = MUNICIPIOS_METROPOLITANOS.filter((nome) => nome !== "Rio de Janeiro");
  assert.deepEqual([...BAIRROS_DO_RIO, ...outros].filter((nome) => !nomes.has(nome)), []);
});

test("toda região tem contorno para acender, menos o interior", () => {
  const contornos = le("data/mapa-rj.svg");
  const semContorno = Object.keys(REGIOES).filter((r) => !contornos.includes(`id="${r}"`));
  assert.deepEqual(semContorno, ["interior"]);
});

test("em qualquer vista, o IMPA Tech e os lugares dela ficam dentro do quadro", () => {
  for (const turma of turmas(60)) {
    for (const regiao of VISTAS) {
      const quadro = quadroDa(regiao, turma);
      const centros = espalha(turma, quadro, regiao);
      const campus = noQuadro({ x: 0, y: 0 }, quadro);
      const emCena = centros.filter((_, i) => !regiao || turma[i].region === regiao);
      for (const { x, y } of [campus, ...emCena]) {
        const onde = `${regiao} (${x.toFixed(1)}, ${y.toFixed(1)})`;
        assert.ok(x >= -0.5 && x <= 100.5 && y >= -0.5 && y <= 75.5, onde);
      }
    }
  }
});

test("os círculos em cena não cobrem uns aos outros nem o alfinete", () => {
  for (const turma of turmas(60)) {
    for (const regiao of VISTAS) {
      const quadro = quadroDa(regiao, turma);
      const campus = noQuadro({ x: 0, y: 0 }, quadro);
      const circulos = espalha(turma, quadro, regiao)
        .map((centro, i) => ({ ...centro, raio: DIAMETRO[turma[i].students] / 2, ...turma[i], ...centro }))
        .filter((c) => !regiao || c.region === regiao);
      circulos.push({ name: "IMPA Tech", x: campus.x, y: campus.y - 3.1, raio: 2.7 });
      circulos.forEach((a, i) => {
        for (const b of circulos.slice(i + 1)) {
          const sobra = Math.hypot(a.x - b.x, a.y - b.y) - a.raio - b.raio;
          assert.ok(sobra > -0.6, `${regiao}: ${a.name} e ${b.name} (${sobra.toFixed(2)})`);
        }
      });
    }
  }
});

test("o nome do IMPA Tech troca de lado ou some quando não cabe", () => {
  const quadro = { x: -30, y: -20, largura: 56 };
  const { x, y } = noQuadro({ x: 0, y: 0 }, quadro);
  const aDireita = { x: x + 8, y: y - 5 };
  const aEsquerda = { x: x - 8, y: y - 5 };
  assert.equal(ladoDoNome(quadro, []), "direita");
  assert.equal(ladoDoNome(quadro, [aDireita]), "esquerda");
  assert.equal(ladoDoNome(quadro, [aDireita, aEsquerda]), null);
  // Na borda direita do mapa.
  assert.equal(ladoDoNome({ ...quadro, x: -52 }, []), "esquerda");
});

test("a frase dos lugares acerta o singular e o zero", () => {
  assert.equal(lugaresPorExtenso(29, 6), "29 bairros do Rio e de 6 outros municípios");
  assert.equal(lugaresPorExtenso(8, 1), "8 bairros do Rio e de outro município");
  assert.equal(lugaresPorExtenso(1, 0), "1 bairro do Rio");
  assert.equal(lugaresPorExtenso(0, 3), "3 municípios do estado");
});

test("a distância é em linha reta, com no mínimo 1 km", () => {
  assert.equal(distanciaEmKm({ x: 3, y: -4 }), 5);
  assert.equal(distanciaEmKm({ x: 0.1, y: 0.2 }), 1);
});
