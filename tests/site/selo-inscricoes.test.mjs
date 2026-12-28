import assert from "node:assert/strict";
import { test } from "node:test";
import { EDITION_CONFIG } from "../../config/edition.ts";
import { buildRegistrationBadge, openingBadge } from "../../lib/edition-badge.ts";

const config = { editionLabel: "Ciclo 2027.1", registrationOpensOn: "2027-01-05" };

/** Texto do selo, com o espaço que não quebra trocado por um comum. */
function selo(mudancas = {}, cfg = config) {
  const edicao = {
    code: "2027.1",
    status: "inscricoes_abertas",
    registration_open: false,
    registration_closed_at: null,
    exam_open: false,
    ...mudancas,
  };
  return buildRegistrationBadge(edicao, cfg).replaceAll("\u00a0", " ");
}

test("antes da abertura, o selo mostra a data", () => {
  assert.equal(selo(), "Inscrições 2027.1 a partir de 5 de janeiro");
  // API ainda sem o campo, durante o deploy.
  assert.equal(
    selo({ registration_closed_at: undefined }),
    "Inscrições 2027.1 a partir de 5 de janeiro",
  );
});

test("abrir e encerrar para testar, antes do dia, não muda o selo", () => {
  for (const hora of ["2026-12-30T18:00:00Z", "2027-01-05T02:59:59Z"]) {
    assert.equal(
      selo({ registration_closed_at: hora }),
      "Inscrições 2027.1 a partir de 5 de janeiro",
      hora,
    );
  }
});

test("depois de abrirem e serem encerradas, o selo diz encerradas", () => {
  // 5 de janeiro começa às 3h UTC em Brasília.
  for (const hora of ["2027-01-05T03:00:00Z", "2027-02-14T02:00:00.123456Z"]) {
    assert.equal(
      selo({ registration_closed_at: hora }),
      "Inscrições 2027.1 encerradas",
      hora,
    );
  }
});

test("inscrições abertas, prova e ciclo têm prioridade sobre encerradas", () => {
  const encerradas = { registration_closed_at: "2027-02-14T02:00:00Z" };
  assert.equal(selo({ registration_open: true }), "Inscrições 2027.1 abertas");
  assert.equal(
    selo({ ...encerradas, exam_open: true }),
    "Prova seletiva 2027.1 aberta",
  );
  assert.equal(
    selo({ ...encerradas, status: "em_andamento" }),
    "Ciclo 2027.1 em andamento",
  );
  assert.equal(
    selo({ ...encerradas, status: "encerrada" }),
    "Ciclo 2027.1 encerrado",
  );
});

test("edição sem data no config: em breve até abrir, encerradas depois", () => {
  assert.equal(selo({ code: "2027.2" }), "Inscrições 2027.2 em breve");
  assert.equal(
    selo({ code: "2027.2", registration_closed_at: "2027-06-30T12:00:00Z" }),
    "Inscrições 2027.2 encerradas",
  );
});

test("a data por extenso segue o config", () => {
  const texto = (dia) => openingBadge("2027.1", dia).replaceAll("\u00a0", " ");
  assert.equal(texto("2027-03-01"), "Inscrições 2027.1 a partir de 1º de março");
  assert.equal(texto("2027-12-31"), "Inscrições 2027.1 a partir de 31 de dezembro");
  assert.match(EDITION_CONFIG.registrationOpensOn, /^\d{4}-\d{2}-\d{2}$/);
});
