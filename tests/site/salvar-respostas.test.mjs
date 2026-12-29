import assert from "node:assert/strict";
import { afterEach, beforeEach, mock, test } from "node:test";
import { createAnswerSaver, saveStatusText } from "../../lib/answer-saver.ts";

/** Deixa rodar o que já está pronto para rodar. */
const respira = () => new Promise((resolve) => setImmediate(resolve));

function erro(status, message = "erro") {
  return Object.assign(new Error(message), { status });
}

/** Site de mentira: guarda o que chega e falha quando `falha` devolve um erro. */
function abrir({ falha = () => null, ...opcoes } = {}) {
  const site = {
    salvas: {},
    envios: [],
    pendentes: new Map(),
    encerrada: null,
  };
  site.falha = falha;
  site.saver = createAnswerSaver({
    async send(questao, valor) {
      site.envios.push(`${questao}=${valor}`);
      await respira();
      const problema = site.falha(questao, valor);
      if (problema) throw problema;
      site.salvas[questao] = valor;
    },
    onChange: (pendentes) => (site.pendentes = pendentes),
    onClosed: (mensagem) => (site.encerrada = mensagem),
    ...opcoes,
  });
  return site;
}

async function passar(ms) {
  mock.timers.tick(ms);
  for (let i = 0; i < 8; i += 1) await respira();
}

beforeEach(() => mock.timers.enable({ apis: ["setTimeout", "Date"] }));
afterEach(() => mock.timers.reset());

test("enquanto a pessoa escreve, salva de tempos em tempos sem esperar ela parar", async () => {
  const site = abrir();
  for (const texto of ["P", "Po", "Por", "Porq", "Porqu"]) {
    site.saver.set("q1", texto, 3000);
    await passar(1000);
  }
  assert.deepEqual(site.salvas, { q1: "Por" });
  await passar(3000);
  assert.deepEqual(site.salvas, { q1: "Porqu" });
  assert.equal(site.pendentes.size, 0);
});

test("a última escolha é a que fica, mesmo trocada durante o envio", async () => {
  const site = abrir();
  site.saver.set("q1", "A");
  mock.timers.tick(0);
  await respira();
  site.saver.set("q1", "B");
  assert.equal(site.pendentes.get("q1").value, "B");
  await passar(0);
  assert.deepEqual(site.envios, ["q1=A", "q1=B"]);
  assert.deepEqual(site.salvas, { q1: "B" });
  assert.equal(site.pendentes.size, 0);
});

test("sem conexão, avisa em todas as que faltam e tenta de novo sozinho", async () => {
  const site = abrir({ falha: () => erro(0) });
  site.saver.set("q1", "A");
  site.saver.set("q2", "3");
  await passar(0);
  assert.deepEqual(site.envios, ["q1=A"]);
  for (const id of ["q1", "q2"]) {
    assert.match(site.pendentes.get(id).problem, /^Sem conexão/);
  }
  assert.equal(await site.saver.flush(), false);

  site.falha = () => null;
  await passar(5000);
  assert.deepEqual(site.salvas, { q1: "A", q2: "3" });
  assert.equal(site.pendentes.size, 0);
});

test("login vencido guarda a resposta até a pessoa entrar de novo", async () => {
  const site = abrir({
    falha: () => erro(401, "Sessão inválida ou expirada."),
  });
  site.saver.set("q1", "A");
  await passar(0);
  assert.match(site.pendentes.get("q1").problem, /^Seu login venceu/);
  site.falha = () => null;
  await passar(5000);
  assert.deepEqual(site.salvas, { q1: "A" });
});

test("resposta recusada não trava as outras nem é enviada de novo", async () => {
  const site = abrir({
    falha: (_, valor) =>
      valor === "3x" ? erro(400, "Escreva só o número.") : null,
  });
  site.saver.set("q1", "3x");
  site.saver.set("q2", "B");
  await passar(0);
  assert.deepEqual(site.salvas, { q2: "B" });
  assert.equal(site.pendentes.get("q1").problem, "Escreva só o número.");
  assert.equal(await site.saver.flush(), false);
  assert.deepEqual(site.envios, ["q1=3x", "q2=B"]);

  site.saver.set("q1", "3");
  assert.equal(await site.saver.flush(), true);
  assert.deepEqual(site.salvas, { q1: "3", q2: "B" });
});

test("na prova, a recusa sai da fila e não impede a entrega", async () => {
  const recusas = [];
  const site = abrir({
    falha: (questao) => (questao === "q1" ? erro(404, "Saiu da prova.") : null),
    onRefused: (mensagem) => recusas.push(mensagem),
  });
  site.saver.set("q1", "A");
  site.saver.set("q2", "B");
  assert.equal(await site.saver.flush(), true);
  assert.deepEqual(recusas, ["Saiu da prova."]);
  assert.deepEqual(site.salvas, { q2: "B" });
  assert.equal(site.pendentes.size, 0);
});

test("o texto da tela diz se está tudo salvo, salvando ou parado", async () => {
  const site = abrir({ falha: () => erro(0) });
  assert.equal(saveStatusText(site.pendentes), "Tudo salvo");
  site.saver.set("q1", "A");
  assert.equal(saveStatusText(site.pendentes), "Salvando...");
  await passar(0);
  assert.equal(saveStatusText(site.pendentes), "Há resposta sem salvar");
  site.falha = () => null;
  await passar(5000);
  assert.equal(saveStatusText(site.pendentes), "Tudo salvo");

  site.falha = () => erro(400, "Escreva só o número.");
  site.saver.set("q1", "3x");
  await passar(0);
  assert.equal(saveStatusText(site.pendentes), "Há resposta sem salvar");
});

test("o que mudou durante um envio vale mais do que a versão antiga", async () => {
  const site = abrir({
    falha: (_, valor) =>
      valor === "3x" ? erro(400, "Escreva só o número.") : null,
  });
  site.saver.set("q1", "3x");
  site.saver.set("q2", "A");
  mock.timers.tick(0);
  await respira();
  // A primeira ainda está a caminho: a pessoa a corrige e troca a segunda.
  site.saver.set("q1", "3");
  site.saver.set("q2", "B");
  await passar(0);
  assert.deepEqual(site.envios, ["q1=3x", "q1=3", "q2=B"]);
  assert.deepEqual(site.salvas, { q1: "3", q2: "B" });
  assert.equal(site.pendentes.size, 0);
});

test("tentativa encerrada para de enviar e avisa a tela", async () => {
  const site = abrir({ falha: () => erro(409, "O tempo acabou.") });
  site.saver.set("q1", "A");
  site.saver.set("q2", "B");
  await passar(0);
  assert.equal(site.encerrada, "O tempo acabou.");
  assert.deepEqual(site.envios, ["q1=A"]);
  assert.equal(site.pendentes.size, 0);
  await passar(60_000);
  assert.deepEqual(site.envios, ["q1=A"]);
});
