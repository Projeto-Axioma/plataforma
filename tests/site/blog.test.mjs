// Postulado, o blog: do texto escrito no painel ao HTML da página, a capa e a aba no menu.
import assert from "node:assert/strict";
import { test } from "node:test";
import { cloneElement, createElement, isValidElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { publicNavLinks } from "../../config/navigation.ts";
import { renderPostBody } from "../../lib/post-body.ts";
import { coverTurns } from "../../lib/post-cover.ts";

const IMAGEM = { id: "0b5f3b1c-1111-4222-8333-444455556666", width: 800, height: 400 };

/** Troca o desenho de cada fórmula pelo TeX dela: [na linha] ou [[em destaque]]. */
function semKatex(node) {
  if (Array.isArray(node)) return node.map(semKatex);
  if (!isValidElement(node)) return node;
  const desenho = node.props.dangerouslySetInnerHTML?.__html;
  if (!desenho) return cloneElement(node, {}, semKatex(node.props.children));
  const [, tex] = desenho.match(/<annotation encoding="application\/x-tex">(.*?)<\/annotation>/s);
  const escrita = `[${tex.replaceAll("&lt;", "<")}]`;
  return desenho.includes("katex-display") ? `[${escrita}]` : escrita;
}

function html(body) {
  const nodes = renderPostBody({ body, images: [IMAGEM] }, (id) => `/imagens/${id}`);
  return renderToStaticMarkup(createElement("main", null, semKatex(nodes)))
    .replace(/<link[^>]*>/g, "")
    .slice("<main>".length, -"</main>".length);
}

test("HTML escrito no texto aparece como texto", () => {
  const saida = html('<script>alert(1)</script>\n\n<img src=x onerror="alert(1)"> <b>oi</b>');
  assert.doesNotMatch(saida, /<(script|img|b)\b/);
  assert.match(saida, /&lt;script&gt;/);
});

test("links de fora abrem em outra aba, e endereço perigoso não vira link", () => {
  assert.equal(
    html("[IMPA](https://impa.br/a_b)"),
    '<p><a href="https://impa.br/a_b" target="_blank" rel="noopener noreferrer">IMPA</a></p>',
  );
  assert.equal(html("[cursos](/catalogo)"), '<p><a href="/catalogo">cursos</a></p>');
  for (const endereco of [
    "javascript:alert(1)",
    "data:text/html,oi",
    "//outro.com",
    "vbscript:x",
    "impa.br",
  ]) {
    assert.equal(html(`[clique](${endereco})`), "<p>clique</p>", endereco);
  }
});

test("o Markdown não mexe no que está dentro da fórmula", () => {
  assert.equal(
    html("Se $h_1 < h_2$ e $a*b*c$, *então* R$ 5 e R$ 10."),
    "<p>Se [h_1 &lt; h_2] e [a*b*c], <em>então</em> R$ 5 e R$ 10.</p>",
  );
});

test("fórmula em destaque vira parágrafo próprio, mesmo colada no texto", () => {
  assert.equal(html("antes\n$$x_1 = 2$$\ndepois"), "<p>antes</p><p>[[x_1 = 2]]</p><p>depois</p>");
  assert.equal(
    html("1. um\n\n   $$x$$\n\n2. dois"),
    '<ol start="1"><li><p>um</p><p>[[x]]</p></li><li><p>dois</p></li></ol>',
  );
});

test("em código, o cifrão é só um cifrão", () => {
  assert.equal(html("`echo $A$B`"), "<p><code>echo $A$B</code></p>");
  assert.match(html("```\n$$x$$\n```"), /<code[^>]*>\$\$x\$\$<\/code>/);
});

test("Enter muda de linha, e o título da página continua sendo o único h1", () => {
  assert.equal(html("um\ndois"), "<p>um<br/>dois</p>");
  assert.equal(
    html("# Um\n\n### Dois"),
    '<h2 id="um">Um</h2><h3 id="dois">Dois</h3>',
  );
});

test("imagem do texto tem descrição, tamanho e legenda", () => {
  const endereco = `imagem:${IMAGEM.id}`;
  assert.equal(
    html(`![A escada \\[impossível\\]](${endereco} "Escada com $h_1$. \\"Subindo e descendo\\"")`),
    `<figure><img src="/imagens/${IMAGEM.id}" alt="A escada [impossível]" width="800" ` +
      'height="400" loading="lazy" decoding="async"/><figcaption>Escada com [h_1]. ' +
      "&quot;Subindo e descendo&quot;</figcaption></figure>",
  );
  assert.equal(html(`![Só a descrição](${endereco})`).includes("figcaption"), false);
  // De outro site ou apagada: fica a descrição.
  assert.equal(html("veja ![um gráfico](https://outro.com/a.png)"), "<p>veja um gráfico</p>");
});

test("cada texto tem a sua capa, sempre a mesma", () => {
  const capa = coverTurns("frases-de-escher");
  assert.deepEqual(capa, coverTurns("frases-de-escher"));
  assert.equal(capa.length, 12);
  const capas = new Set();
  const giros = new Set();
  for (let numero = 0; numero < 200; numero += 1) {
    const turns = coverTurns(`texto-${numero}`);
    turns.forEach((giro) => giros.add(giro));
    capas.add(turns.join());
  }
  assert.deepEqual([...giros].sort((a, b) => a - b), [0, 90, 180, 270]);
  assert.equal(capas.size, 200);
});

test("o blog entra no menu depois do Contato, e só quando há texto no ar", () => {
  const enderecos = (links) => links.map(({ href }) => href);
  assert.deepEqual(enderecos(publicNavLinks(true)).slice(-2), ["/contato", "/postulado"]);
  assert.equal(enderecos(publicNavLinks(false)).includes("/postulado"), false);
});
