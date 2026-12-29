import assert from "node:assert/strict";
import { test } from "node:test";
import {
  BAIRROS_DO_RIO,
  MUNICIPIOS_METROPOLITANOS,
  bairroPadronizado,
} from "../../data/localidades.ts";

test("bairro do Rio fica com uma grafia só", () => {
  const casos = {
    "sao cristovao": "São Cristóvão",
    "  MÉIER ": "Méier",
    "Barra  da   tijuca": "Barra da Tijuca",
    "freguesia (jacarepagua)": "Freguesia (Jacarepaguá)",
  };
  for (const [digitado, esperado] of Object.entries(casos)) {
    assert.equal(bairroPadronizado("Rio de Janeiro", digitado), esperado);
  }
});

test("bairro fora da lista e de outro município fica como a pessoa escreveu", () => {
  assert.equal(bairroPadronizado("Rio de Janeiro", " Morro  do Pinto "), "Morro do Pinto");
  // Há um Centro e uma Glória em quase todo município: nada de supor o do Rio.
  assert.equal(bairroPadronizado("Niterói", "gloria"), "gloria");
});

test("as listas não repetem nomes", () => {
  assert.equal(MUNICIPIOS_METROPOLITANOS.length, 22);
  for (const lista of [MUNICIPIOS_METROPOLITANOS, BAIRROS_DO_RIO]) {
    assert.equal(new Set(lista.map((n) => n.toLowerCase())).size, lista.length);
  }
});
