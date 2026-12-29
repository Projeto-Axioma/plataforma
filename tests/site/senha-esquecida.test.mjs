import assert from "node:assert/strict";
import { test } from "node:test";
import { dateTimeText } from "../../lib/date-time.ts";
import {
  codeFromHash,
  mailtoUrl,
  newPasswordUrl,
  passwordResetMessage,
} from "../../lib/password-reset.ts";

const SITE = "https://axioma.exemplo.org";
const CODE = "Ab-_".repeat(10) + "xyA";
const LINK = {
  email: "ana+axioma@exemplo.org",
  full_name: "Ana & Bia",
  code: CODE,
  expires_at: "2026-12-31T02:15:00Z",
};

test("o código sai do endereço que o ADM mandou", () => {
  const url = new URL(newPasswordUrl(SITE, CODE));
  assert.equal(url.pathname, "/recuperar-senha/nova");
  assert.equal(codeFromHash(url.hash), CODE);
  // Fica só no fragmento, que o navegador não manda ao servidor.
  assert.equal(url.search, "");
  assert.ok(!url.pathname.includes(CODE));
});

test("pontuação colada no fim do endereço não estraga o código", () => {
  for (const sobra of [".", ")", ">", "&utm_source=email", "%0D"]) {
    assert.equal(codeFromHash(`#codigo=${CODE}${sobra}`), CODE);
  }
});

test("endereço sem código, ou cortado, não vira código", () => {
  for (const hash of ["", "#", "#codigo=", "#codigo=abc", `#outro=${CODE}`, CODE]) {
    assert.equal(codeFromHash(hash), null, hash);
  }
});

test("a mensagem diz de quem é, até quando vale e leva o link", () => {
  const { body } = passwordResetMessage(LINK, SITE);
  assert.match(body, /^Olá, Ana & Bia!\n/);
  assert.ok(body.includes(`\n${newPasswordUrl(SITE, CODE)}\n`));
  // 02h15 em UTC ainda é a noite do dia 30 no horário de Brasília.
  assert.ok(body.includes("vale até 30/12/2026 às 23:15 e só"));
  assert.equal(dateTimeText("2026-12-28T22:43:00Z"), "28/12/2026 às 19:43");
});

test("o endereço de e-mail abre com destinatário, assunto e mensagem inteiros", () => {
  const message = passwordResetMessage(LINK, SITE);
  const url = new URL(mailtoUrl(LINK.email, message));
  assert.equal(url.protocol, "mailto:");
  assert.equal(url.pathname, "ana%2Baxioma@exemplo.org");
  assert.equal(url.hash, "");
  assert.deepEqual([...url.searchParams.keys()], ["subject", "body"]);
  assert.equal(url.searchParams.get("subject"), message.subject);
  assert.equal(
    url.searchParams.get("body"),
    message.body.replaceAll("\n", "\r\n"),
  );
});
