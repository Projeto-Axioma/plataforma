// Os botões do editor do Postulado: o que cada um faz com o texto e com a seleção.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  imageMarkdown,
  insertBlock,
  linkEdit,
  prefixLines,
  surround,
} from "../../lib/markdown-edit.ts";

/** Aplica o botão ao texto com a seleção entre colchetes e devolve do mesmo jeito. */
function aperta(marcado, botao) {
  const start = marcado.indexOf("[");
  const end = marcado.indexOf("]") - 1;
  const value = marcado.replace("[", "").replace("]", "");
  const { from, to, text, select } = botao({ value, start, end });
  const novo = value.slice(0, from) + text + value.slice(to);
  const [a, b] = select.map((posicao) => from + posicao);
  return `${novo.slice(0, a)}[${novo.slice(a, b)}]${novo.slice(b)}`;
}

test("negrito põe e tira as marcas, sem colar nos espaços", () => {
  const negrito = (texto) => surround(texto, "**", "**", "negrito");
  assert.equal(aperta("uma [palavra] só", negrito), "uma **[palavra]** só");
  assert.equal(aperta("uma **[palavra]** só", negrito), "uma [palavra] só");
  assert.equal(aperta("uma[ palavra ]só", negrito), "uma **[palavra]** só");
  assert.equal(aperta("fim []", negrito), "fim **[negrito]**");
});

test("lista marca as linhas inteiras da seleção e desmarca de novo", () => {
  const lista = (texto) => prefixLines(texto, "- ", "item");
  assert.equal(aperta("a\nb[b\nc]c\nd", lista), "a\n[- bb\n- cc]\nd");
  assert.equal(aperta("a\n[- bb\n- cc]\nd", lista), "a\n[bb\ncc]\nd");
  assert.equal(aperta("[linha\n]outra", lista), "- [linha]\noutra");
  assert.equal(aperta("a\n\n[]", lista), "a\n\n- [item]");
  assert.equal(aperta("[]\na", lista), "- [item]\na");
});

test("link deixa selecionado o que falta escrever", () => {
  assert.equal(aperta("no [site]", linkEdit).replace("[site]", "(site)"), "no (site)([https://])");
  const { text, select } = linkEdit({ value: "https://impa.br", start: 0, end: 15 });
  assert.equal(text, "[texto do link](https://impa.br)");
  assert.equal(text.slice(...select), "texto do link");
});

test("bloco fica em um parágrafo só dele, com o cursor depois", () => {
  const bloco = (texto) => insertBlock(texto, "BLOCO");
  assert.equal(aperta("antes[] depois", bloco), "antes\n\nBLOCO\n\n[]depois");
  assert.equal(aperta("antes\n\n[]", bloco), "antes\n\nBLOCO\n\n[]");
  assert.equal(aperta("[]", bloco), "BLOCO\n\n[]");
});

test("colchetes na descrição e aspas na legenda não fecham a marca da imagem", () => {
  assert.equal(
    imageMarkdown("1", " A escada [impossível]\n", 'Escada. "Subindo e descendo"'),
    '![A escada \\[impossível\\]](imagem:1 "Escada. \\"Subindo e descendo\\"")',
  );
  assert.equal(imageMarkdown("1", "Só a descrição", " "), "![Só a descrição](imagem:1)");
});
