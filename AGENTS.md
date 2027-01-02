<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

# Projeto Axioma — IMPA Tech

Plataforma web do Projeto Axioma: site público e área logada (`/painel`) em `pt-BR` com Next.js 16 App Router, React 19 e Tailwind CSS v4, mais a API em Python (FastAPI, PostgreSQL, Alembic) em `api/` e o servidor MCP em `mcp/`. A visão geral, o deploy e como rodar tudo localmente estão no `README.md`.

## Commands
- Install (frontend): `npm ci`
- Dev server: `npm run dev` (porta 5000)
- Lint: `npm run lint`
- Typecheck: `npx tsc --noEmit`
- Production build: `npm run build`
- Front-end tests: `npm run test:scripts` e `node --experimental-strip-types --disable-warning=ExperimentalWarning --disable-warning=MODULE_TYPELESS_PACKAGE_JSON --test "tests/site/*.test.mjs"`
- API: `cd api && uv sync && uv run ruff check . && uv run pytest -q`
- MCP: `cd mcp && uv sync && uv run ruff check . && uv run pytest -q`
- Tudo local: `docker compose up` (site 5000, API 5001, PostgreSQL 5432)

## Structure
- `app/` — Rotas do App Router: páginas públicas (`sobre`, `catalogo`, `equipe`, `selecao`, `contato`, `privacidade`, `cadastro`, `entrar`, `recuperar-senha`, `presenca`, `postulado`), a área logada em `painel/`, `layout.tsx`, `sitemap.ts`, `robots.ts` e os tokens de tema Tailwind v4 (`globals.css`)
- `components/` — Seções e páginas públicas (`Hero`, `About`, `Historia`, `HowItWorks`, `Eligibility`, `Selection`, `Frase`, `Contact`, `PrivacyNotice`, `Navbar`, `Footer`, `Friso`, `Reveal`), os painéis por módulo (`enrollment/`, `selection/`, `academic/`, `attendance/`, `activities/`, `forum/`, `blog/`, `operations/`, `team/`, `analytics/`, `painel/`) e os `*Workspace` de cada rota do painel
- `config/` — Edição, mídia, equipe e navegação por perfil (`navigation.ts`); `data/` — cursos, calendário, história e contornos do mapa; `lib/` — cliente da API (`api.ts`) e utilitários; `types/index.ts` — Interfaces TypeScript compartilhadas
- `api/` — API FastAPI (`app/api/v1`, `models`, `schemas`, `services`), migrações Alembic e testes (`tests/`)
- `mcp/` — Servidor `axioma-mcp` (acesso só pela API, chave pessoal revogável); tem README próprio
- `scripts/` — Sincronização de fotos do Drive, kill switch, varredura de segredos e geradores dos PDFs de tutorial e do mapa dos alunos (`docs/mapa-dos-alunos.md`)
- `tests/site/` — Testes do site (proxy, CSP, robots, prova on-line, chamada e blog)
- `docs/` — Deploy, integração com o Drive, atividades online e fórum (`docs/atividades-e-forum.md`), chamada (`docs/chamada-pelo-celular.md`), blog (`docs/postulado.md`) e `docs/seguranca/` (auditoria, chaves MCP, resposta a incidente)
- `public/` — Imagens (`brand/`, `images/`) e `llms.txt`

## Invariants
- Preserve Next.js 16 / React 19 conventions; consult `node_modules/next/dist/docs/` before using unfamiliar APIs.
- Use Tailwind v4 `@theme` color tokens from `app/globals.css` (`primary`, `navbar`, `secondary`, `matematica`, `computacao`, `dados`, `fisica`, `background`) instead of ad-hoc hex values.
- Keep all user-facing copy in Brazilian Portuguese (`pt-BR`).
- Use `uv` for Python dependencies; never run global `pip install`.
- Never hand-edit `package-lock.json` / `uv.lock` or commit `.env*`, OAuth tokens (`token.json`), or service-account credentials.
- Run `npm run lint && npx tsc --noEmit` after TypeScript/Next.js changes.
