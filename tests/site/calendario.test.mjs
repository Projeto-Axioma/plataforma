import assert from "node:assert/strict";
import { test } from "node:test";
import { COURSES_CATALOG } from "../../data/courses.ts";
import { MINICOURSE_PERIODS } from "../../data/schedule.ts";
import {
  courseAnchor,
  datesOf,
  minicoursesInOrder,
  timetableOf,
} from "../../lib/schedule.ts";

const periodo = {
  id: "exemplo",
  firstSaturday: "2027-10-30",
  saturdays: 4,
  skippedSaturdays: ["2027-11-06"],
  blocks: [
    {
      row: 0,
      kind: "minicurso",
      slug: "curso-a",
      start: "2027-10-30",
      end: "2027-11-13",
    },
    {
      row: 1,
      kind: "minicurso",
      slug: "curso-b",
      start: "2027-10-30",
      end: "2027-10-30",
    },
    {
      row: 1,
      kind: "minicurso",
      slug: "curso-a",
      start: "2027-11-20",
      end: "2027-11-20",
    },
  ],
};

test("a grade desconta sábados livres e respeita o início e fim de cada horário", () => {
  const aulas = timetableOf(periodo);
  assert.deepEqual(
    aulas.map((dia) => dia.iso),
    ["2027-10-30", "2027-11-13", "2027-11-20"],
  );
  assert.equal(aulas[0].slots[0].span, 2);
  assert.equal(
    aulas[1].slots[0],
    null,
    "o primeiro bloco continua na linha seguinte",
  );
  assert.equal(aulas[0].slots[1].span, 1);
  assert.equal(
    aulas[1].slots[1].block,
    undefined,
    "sem prolongar a aula anterior",
  );
  assert.equal(aulas[2].slots[0].block, undefined);
  assert.equal(aulas[2].slots[1].block.slug, "curso-a");
  assert.equal(
    datesOf(periodo, "curso-a"),
    "30 de outubro e 13 a 20 de novembro",
  );
});

test("um curso repetido em outro ciclo mantém destinos distintos para os links", () => {
  const outro = { ...periodo, id: "outro" };
  assert.notEqual(
    courseAnchor("curso-a", periodo),
    courseAnchor("curso-a", outro),
  );
  assert.notEqual(courseAnchor("curso-a", periodo), courseAnchor("curso-a"));
  assert.deepEqual(minicoursesInOrder(periodo), ["curso-a", "curso-b"]);
});

test("cada bloco da grade publicada tem um único início e leva ao curso do seu ciclo", () => {
  const destinos = new Set();
  const minicursos = new Set(
    COURSES_CATALOG.filter((c) => c.modality === "minicurso").map(
      (c) => c.slug,
    ),
  );
  for (const ciclo of MINICOURSE_PERIODS) {
    const horarios = timetableOf(ciclo);
    const inicios = horarios
      .flatMap((dia) => dia.slots.map((s) => s?.block))
      .filter(Boolean);
    assert.equal(inicios.length, ciclo.blocks.length);
    assert.equal(new Set(inicios).size, ciclo.blocks.length);
    for (const slug of minicoursesInOrder(ciclo)) {
      const destino = courseAnchor(slug, ciclo);
      assert.ok(minicursos.has(slug), slug);
      assert.ok(!destinos.has(destino), destino);
      destinos.add(destino);
      assert.ok(datesOf(ciclo, slug));
    }
    for (const [i, dia] of horarios.entries()) {
      assert.equal(dia.date.getUTCDay(), 6);
      assert.ok(!ciclo.skippedSaturdays?.includes(dia.iso));
      for (const [linha, slot] of dia.slots.entries()) {
        if (!slot?.block) continue;
        assert.equal(slot.block.row, linha);
        assert.equal(slot.block.start, dia.iso);
        assert.equal(slot.block.end, horarios[i + slot.span - 1].iso);
        if (slot.block.slug)
          assert.ok(destinos.has(courseAnchor(slot.block.slug, ciclo)));
      }
    }
  }
});
