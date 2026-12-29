import assert from "node:assert/strict";
import { test } from "node:test";
import { EDITION_CONFIG } from "../../config/edition.ts";
import {
  buildRegistrationBadge,
  closedRegistrationNotice,
  openingBadge,
  registrationPhase,
} from "../../lib/edition-badge.ts";

const config = { editionLabel: "Ciclo 2027.1", registrationOpensOn: "2027-01-05" };

function edicao(mudancas = {}) {
  return {
    code: "2027.1",
    status: "inscricoes_abertas",
    registration_open: false,
    registration_closed_at: null,
    exam_open: false,
    ...mudancas,
  };
}

/** Texto do selo, com o espaço que não quebra trocado por um comum. */
function selo(mudancas = {}, cfg = config) {
  return buildRegistrationBadge(edicao(mudancas), cfg).replaceAll("\u00a0", " ");
}

/** Aviso do formulário de inscrição em um dado momento. */
function aviso(mudancas, agora) {
  return closedRegistrationNotice(edicao(mudancas), config, Date.parse(agora));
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

test("o formulário diz que as inscrições ainda vão abrir, e não que acabaram", () => {
  const abrem = "As inscrições do Ciclo 2027.1 abrem em 5 de janeiro.";
  assert.equal(registrationPhase(edicao(), config), "em_breve");
  assert.equal(aviso({}, "2026-12-28T19:49:00Z"), abrem);
  // Abrir e fechar para testar antes do dia não muda o aviso.
  const teste = { registration_closed_at: "2026-12-30T18:00:00Z" };
  assert.equal(registrationPhase(edicao(teste), config), "em_breve");
  assert.equal(aviso(teste, "2027-01-05T02:59:59Z"), abrem);
});

test("no dia da abertura, o formulário não promete uma data que já chegou", () => {
  assert.equal(
    aviso({}, "2027-01-05T03:00:00Z"),
    "As inscrições do Ciclo 2027.1 ainda não abriram.",
  );
  // Edição sem data no config.
  assert.equal(
    aviso({ code: "2027.2" }, "2027-06-01T12:00:00Z"),
    "As inscrições do Ciclo 2027.2 ainda não abriram.",
  );
});

test("o formulário só diz encerradas depois de elas terem aberto", () => {
  const depois = [
    { registration_closed_at: "2027-02-14T02:00:00Z" },
    { exam_open: true },
    { status: "em_andamento" },
    { status: "encerrada" },
  ];
  for (const mudancas of depois) {
    assert.equal(registrationPhase(edicao(mudancas), config), "encerrada");
    assert.equal(
      aviso(mudancas, "2027-02-20T12:00:00Z"),
      "As inscrições do Ciclo 2027.1 estão encerradas.",
    );
  }
  const aberta = { registration_open: true, exam_open: true };
  assert.equal(registrationPhase(edicao(aberta), config), "aberta");
});
