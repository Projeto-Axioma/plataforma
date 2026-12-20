// Testes da T-14 (docs/seguranca/tarefas-pendentes.md): proxy, imagens, robots e noindex.
// Rodar na raiz do repositório (mesmas opções do script sync:fotos). O padrão com glob
// vai entre aspas porque, no Node 22, passar só a pasta (tests/site/) falha:
//   node --experimental-strip-types --disable-warning=ExperimentalWarning \
//        --disable-warning=MODULE_TYPELESS_PACKAGE_JSON --test "tests/site/*.test.mjs"
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

let variante = 0;

// O next.config.ts lê o ambiente ao ser carregado; cada carga usa uma URL diferente para
// o Node não devolver o módulo em cache.
async function carregarConfig(env = {}) {
  const anterior = { ...process.env };
  Object.assign(process.env, { NODE_ENV: "production", API_INTERNAL_URL: "http://api.exemplo:9", ...env });
  try {
    const modulo = await import(`../../next.config.ts?variante=${++variante}`);
    return modulo.default;
  } finally {
    for (const chave of Object.keys(process.env)) {
      if (!(chave in anterior)) delete process.env[chave];
    }
    Object.assign(process.env, anterior);
  }
}

// WEB-01: só a API versionada passa pelo proxy; /docs, /redoc, /openapi.json e /health não.
test("o proxy /api/backend só repassa /api/v1", async () => {
  const config = await carregarConfig();
  const regras = await config.rewrites();
  assert.deepEqual(regras, [
    {
      source: "/api/backend/api/v1/:path*",
      destination: "http://api.exemplo:9/api/v1/:path*",
    },
  ]);
  for (const regra of regras) {
    assert.ok(
      regra.source.startsWith("/api/backend/api/v1/"),
      `a regra ${regra.source} é mais ampla que a API versionada`,
    );
  }
});

// WEB-04: o otimizador de imagens só aceita as imagens estáticas do site, sem query string.
test("o otimizador de imagens aceita só /images/** e /brand/**", async () => {
  const config = await carregarConfig();
  assert.deepEqual(config.images?.localPatterns, [
    { pathname: "/images/**", search: "" },
    { pathname: "/brand/**", search: "" },
  ]);
});

// WEB-02: a CSP completa bloqueia (não é mais só relatório) e os demais cabeçalhos continuam.
test("a CSP completa bloqueia e os cabeçalhos de segurança continuam presentes", async () => {
  const config = await carregarConfig();
  const [{ source, headers }] = await config.headers();
  assert.equal(source, "/:path*");
  const valores = Object.fromEntries(headers.map((h) => [h.key, h.value]));
  assert.equal(valores["X-Frame-Options"], "DENY");
  assert.equal(valores["X-Content-Type-Options"], "nosniff");
  assert.match(valores["Strict-Transport-Security"], /max-age=\d+/);
  assert.equal(
    valores["Content-Security-Policy-Report-Only"],
    undefined,
    "a política não pode ficar só em modo de relatório",
  );
  const csp = valores["Content-Security-Policy"] ?? "";
  for (const diretiva of [
    "default-src 'self'",
    "img-src 'self' data: blob:",
    "connect-src 'self'",
    "object-src 'none'",
    "frame-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ]) {
    assert.ok(csp.split("; ").includes(diretiva), `faltou "${diretiva}" na CSP: ${csp}`);
  }
  assert.ok(!csp.includes("unsafe-eval"), "unsafe-eval só é permitido em development");
});

test("em development a CSP libera o que o servidor de desenvolvimento exige", async () => {
  const config = await carregarConfig({ NODE_ENV: "development" });
  const [{ headers }] = await config.headers();
  const csp = headers.find((h) => h.key === "Content-Security-Policy").value;
  assert.match(csp, /script-src 'self' 'unsafe-inline' 'unsafe-eval'/);
  assert.match(csp, /connect-src 'self' ws: wss:/);
  assert.ok(!headers.some((h) => h.key === "Strict-Transport-Security"));
});

// WEB-09: robots.txt desautoriza o painel e a API e mantém liberados os robôs de IA.
test("robots.txt bloqueia /painel e /api e libera os robôs de IA", async () => {
  const { default: robots } = await import("../../app/robots.ts");
  const { rules } = robots();
  const [todos, ia] = rules;
  assert.equal(todos.userAgent, "*");
  for (const regra of [todos, ia]) {
    assert.equal(regra.allow, "/");
    assert.ok(regra.disallow.includes("/painel"));
    assert.ok(regra.disallow.includes("/api/"));
    assert.ok(!regra.disallow.includes("/"), "o robots.txt não pode bloquear o site inteiro");
  }
  assert.deepEqual(ia.userAgent, [
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "PerplexityBot",
    "Perplexity-User",
    "ClaudeBot",
    "Claude-SearchBot",
    "Claude-User",
    "Google-Extended",
    "Applebot-Extended",
  ]);
});

// WEB-09: todas as telas do painel herdam o noindex do layout.
test("o layout do painel marca todas as telas com noindex", () => {
  const fonte = readFileSync(new URL("../../app/painel/layout.tsx", import.meta.url), "utf8");
  assert.match(fonte, /robots:\s*\{\s*index:\s*false,\s*follow:\s*false\s*\}/);
});
