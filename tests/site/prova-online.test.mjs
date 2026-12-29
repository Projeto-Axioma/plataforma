// Revisão externa, achado 13: a tela da prova não mostra "0.0" antes da publicação do
// resultado, e o cronômetro só avisa que a prova acabou quando ela de fato acabou.
// Rodar na raiz do repositório:
//   node --experimental-strip-types --disable-warning=ExperimentalWarning \
//        --disable-warning=MODULE_TYPELESS_PACKAGE_JSON --test tests/site/
import assert from "node:assert/strict";
import { test } from "node:test";

import { attemptIsFinished, visibleExamScore } from "../../lib/exam-result.ts";

function estado({ status = "corrigida", score = null, publicado = false } = {}) {
  return {
    attempt: {
      id: "t1",
      status,
      started_at: "2027-01-10T12:00:00Z",
      expires_at: "2027-01-10T15:00:00Z",
      submitted_at: "2027-01-10T13:00:00Z",
      score,
    },
    questions: [],
    answers: [],
    max_score: 10,
    remaining_seconds: 0,
    results_published: publicado,
  };
}

test("sem resultado publicado a nota não aparece, nem como zero", () => {
  assert.equal(visibleExamScore(estado({ score: null, publicado: false })), null);
  assert.equal(visibleExamScore(estado({ score: null, publicado: true })), null);
  assert.equal(visibleExamScore(estado({ score: 7.5, publicado: false })), null);
  assert.equal(visibleExamScore(null), null);
});

test("com o resultado publicado a nota aparece, inclusive zero", () => {
  assert.equal(visibleExamScore(estado({ score: 7.5, publicado: true })), 7.5);
  assert.equal(visibleExamScore(estado({ score: 0, publicado: true })), 0);
});

test("só conta como encerrada a tentativa que saiu de em andamento", () => {
  assert.equal(attemptIsFinished(estado({ status: "em_andamento" })), false);
  assert.equal(attemptIsFinished(estado({ status: "corrigida" })), true);
  assert.equal(attemptIsFinished(estado({ status: "enviada" })), true);
  assert.equal(attemptIsFinished({ ...estado(), attempt: null }), false);
});

test("a tela da prova usa a nota visível e reabre a atualização que falhou", async () => {
  const { readFileSync } = await import("node:fs");
  const runner = readFileSync(
    new URL("../../components/selection/OnlineExamRunner.tsx", import.meta.url),
    "utf8",
  );
  assert.doesNotMatch(runner, /attempt\.score \?\? 0/);
  assert.match(runner, /visibleExamScore\(state\)/);
  assert.match(runner, /Nota divulgada com o resultado/);
  // Falha na atualização do fim do tempo: a trava é liberada para tentar de novo.
  assert.match(runner, /\.catch\(\(\) => \{[\s\S]*?expiredRefreshSentRef\.current = false/);
  // Entregar com resposta por salvar a deixaria de fora.
  assert.match(
    runner,
    /if \(!\(await saver\.flush\(\)\)\) \{[\s\S]*?return;\s*\}\s*showState\(await submitExamAttempt\(\)\)/,
  );
  // O aviso de prova enviada depende do status, não só de a atualização ter respondido.
  assert.match(runner, /if \(attemptIsFinished\(updated\)\) \{\s*onAttemptSubmitted\?\.\(\);/);
});
