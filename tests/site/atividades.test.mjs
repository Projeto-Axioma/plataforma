import assert from "node:assert/strict";
import { test } from "node:test";
import {
  gradeFromPoints,
  isNumberText,
  optionLetter,
  pointsText,
  shareOfAverage,
} from "../../lib/activity-text.ts";
import { durationText } from "../../lib/date-time.ts";
import { countText, listText, numberText } from "../../lib/text.ts";

test("números e contagens em português", () => {
  assert.equal(numberText(8.5), "8,5");
  assert.equal(pointsText(1), "1 ponto");
  assert.equal(pointsText(1.5), "1,5 ponto");
  assert.equal(pointsText(0), "0 pontos");
  assert.equal(pointsText(2.25), "2,25 pontos");
  assert.equal(countText(12, "aluno", "alunos"), "12 alunos");
  assert.equal(listText(["1", "3", "5"]), "1, 3 e 5");
  assert.equal(listText(["4"]), "4");
  assert.equal(durationText(90), "1 hora e 30 minutos");
  assert.equal(durationText(121), "2 horas e 1 minuto");
  assert.equal(durationText(45), "45 minutos");
  assert.equal(optionLetter(0) + optionLetter(5), "AF");
});

test("a nota sai na escala da planilha", () => {
  assert.equal(gradeFromPoints(17, 20, 10), 8.5);
  assert.equal(gradeFromPoints(1, 3, 10), 3.33);
});

test("peso na média conta as outras colunas da turma, e não a própria", () => {
  const colunas = [
    { id: "p1", weight: 2 },
    { id: "l1", weight: 1 },
  ];
  assert.equal(shareOfAverage(1, colunas, null), 0.25);
  assert.equal(shareOfAverage(2, colunas, "l1"), 0.5);
  assert.equal(shareOfAverage(1, [], null), 1);
});

test("aceita o mesmo número que a API", () => {
  for (const certo of [
    "3,5",
    "3.5",
    "-2",
    "−2",
    "+4",
    "7/3",
    " 7 / 3 ",
    "0,1/0,3",
    "1 000",
  ]) {
    assert.ok(isNumberText(certo), certo);
  }
  for (const errado of [
    "",
    "3x",
    "3,",
    ",5",
    "1/",
    "x=2",
    "1/2/3",
    "1,2,3",
    "3²",
  ]) {
    assert.ok(!isNumberText(errado), errado);
  }
});
