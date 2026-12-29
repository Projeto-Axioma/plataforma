import assert from "node:assert/strict";
import { test } from "node:test";
import { hasMath, splitMath } from "../../lib/math-text.ts";

/** Fórmula na linha vira <x>, em destaque vira <<x>>, e o texto fica como está. */
function marcado(texto) {
  return splitMath(texto)
    .map(({ text, math }) =>
      math === "block" ? `<<${text}>>` : math === "inline" ? `<${text}>` : text,
    )
    .join("|");
}

test("separa as fórmulas do texto", () => {
  assert.equal(
    marcado("Se $x^2 = 4$, quem é $x$?"),
    "Se |<x^2 = 4>|, quem é |<x>|?",
  );
  assert.equal(marcado("$a$$b$"), "<a>|<b>");
  assert.equal(marcado("sem fórmula"), "sem fórmula");
  assert.deepEqual(splitMath(""), []);
});

test("a fórmula em destaque fica em uma linha só dela", () => {
  assert.equal(
    marcado("Calcule:\n$$\n\\int_0^1 x\\,dx\n$$\ne justifique."),
    "Calcule:|<<\\int_0^1 x\\,dx>>|e justifique.",
  );
});

test("preço em reais continua texto", () => {
  for (const texto of [
    "R$ 5,00 e R$ 10,00",
    "de R$5 a R$10",
    "custa R$ 5",
    "$ solto",
    "um $ aqui e outro $ ali",
  ]) {
    assert.equal(hasMath(texto), false, texto);
  }
  assert.equal(marcado("R$ 5 vezes $n$"), "R$ 5 vezes |<n>");
});

test("cifrão com barra é só um cifrão", () => {
  assert.equal(marcado("\\$5 e \\$6"), "$5 e $6");
  assert.equal(marcado("$\\text{R\\$ }5$"), "<\\text{R\\$ }5>");
});

test("fórmula na linha não atravessa a quebra de linha", () => {
  assert.equal(hasMath("abre $x\ne fecha$ depois"), false);
});
