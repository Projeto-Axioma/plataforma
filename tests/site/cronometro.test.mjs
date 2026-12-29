import assert from "node:assert/strict";
import { afterEach, mock, test } from "node:test";
import { startStopwatch } from "../../lib/stopwatch.ts";

afterEach(() => mock.restoreAll());

/** Os dois relógios do aparelho, em milissegundos, mudados à mão. */
function relogios() {
  const agora = { sistema: 1_000_000, continuo: 500 };
  mock.method(Date, "now", () => agora.sistema);
  mock.method(performance, "now", () => agora.continuo);
  return agora;
}

test("o tempo continua a contar enquanto o celular dorme", () => {
  const agora = relogios();
  const passados = startStopwatch();
  agora.sistema += 60_000;
  agora.continuo += 60_000;
  assert.equal(passados(), 60);
  // Dez minutos com a tela apagada: só o relógio do sistema anda.
  agora.sistema += 600_000;
  assert.equal(passados(), 660);
});

test("atrasar o relógio do aparelho não dá mais tempo de prova", () => {
  const agora = relogios();
  const passados = startStopwatch();
  agora.sistema -= 3_600_000;
  assert.equal(passados(), 0);
  agora.continuo += 5_000;
  assert.equal(passados(), 5);
});
