import assert from "node:assert/strict";
import { afterEach, beforeEach, mock, test } from "node:test";
import {
  phoneIsRemembered,
  rememberPhone,
  savedStep,
  saveStep,
} from "../../lib/checkin-memory.ts";
import { dateText } from "../../lib/date-time.ts";
import { frameAt } from "../../lib/qr-frames.ts";

test("o QR da sala mostra o código que está na vez", () => {
  const frames = [
    { svg_data_uri: "primeiro", seconds: 2.5 },
    { svg_data_uri: "segundo", seconds: 10 },
  ];
  const shown = (elapsed) => frameAt(frames, elapsed)?.svg_data_uri;
  assert.equal(shown(0), "primeiro");
  assert.equal(shown(2.4), "primeiro");
  assert.equal(shown(2.5), "segundo");
  assert.equal(shown(12.4), "segundo");
  // Acabaram, e a internet não trouxe outros: melhor nenhum do que um vencido.
  assert.equal(shown(12.5), undefined);
  assert.equal(frameAt([], 0), null);
});

test("a data da aula não muda com o fuso", () => {
  assert.equal(dateText("2027-03-13"), "13/03/2027");
});

/** Armazenamento do navegador, só com o que a página usa. */
function memoryStorage() {
  const saved = new Map();
  return {
    getItem: (key) => saved.get(key) ?? null,
    setItem: (key, value) => saved.set(key, value),
    removeItem: (key) => saved.delete(key),
  };
}

beforeEach(() => {
  mock.timers.enable({ apis: ["Date"], now: 0 });
  globalThis.sessionStorage = memoryStorage();
  globalThis.localStorage = memoryStorage();
});

afterEach(() => mock.timers.reset());

const minutes = (count) => mock.timers.tick(count * 60_000);

test("o QR lido dura dez minutos na aba, o tempo de entrar na conta", () => {
  assert.equal(savedStep(), null);
  const step = { name: "lido", scan: { course_name: "Análise" } };
  saveStep(step);
  minutes(9);
  assert.deepEqual(savedStep(), step);
  minutes(1);
  assert.equal(savedStep(), null);
});

test("a presença marcada fica à vista por meia hora, e recomeçar a apaga", () => {
  const step = { name: "marcado", result: { status: "aguardando" } };
  saveStep(step);
  minutes(29);
  assert.deepEqual(savedStep(), step);
  saveStep(null);
  assert.equal(savedStep(), null);
});

test("navegador que recusa o armazenamento não derruba a página", () => {
  const refuse = () => {
    throw new Error("SecurityError");
  };
  const refusing = { getItem: refuse, setItem: refuse, removeItem: refuse };
  globalThis.sessionStorage = refusing;
  globalThis.localStorage = refusing;
  saveStep({ name: "lido", scan: {} });
  saveStep(null);
  assert.equal(savedStep(), null);
  rememberPhone();
  assert.equal(phoneIsRemembered(), false);
});

test("o celular cadastrado é lembrado", () => {
  assert.equal(phoneIsRemembered(), false);
  rememberPhone();
  assert.equal(phoneIsRemembered(), true);
});
