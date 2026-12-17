<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

# Projeto Axioma — IMPA Tech

Plataforma web do Projeto Axioma (atualmente landing page em `pt-BR` com Next.js 16 App Router, React 19, Tailwind CSS v4 e Framer Motion; evoluirá para incluir API em Python, PostgreSQL e integração com Google Drive).

## Commands
- Install (frontend): `npm ci`
- Dev server: `npm run dev`
- Lint: `npm run lint`
- Typecheck: `npx tsc --noEmit`
- Production build: `npm run build`
- Python env (quando a API for adicionada): `uv sync` / `uv run pytest -q`

## Structure
- `app/` — Layout do App Router (`layout.tsx`), página principal (`page.tsx`) e tokens de tema Tailwind v4 (`globals.css`)
- `components/` — Seções da página (`Hero`, `About`, `HowItWorks`, `Eligibility`, `Selection`, `Contact`), `StoryCarousel`, `Navbar`, `Footer`, `Reveal`
- `types/index.ts` — Interfaces TypeScript compartilhadas
- `public/` — Logos e SVGs estáticos

## Invariants
- Preserve Next.js 16 / React 19 conventions; consult `node_modules/next/dist/docs/` before using unfamiliar APIs.
- Use Tailwind v4 `@theme` color tokens from `app/globals.css` (`primary`, `navbar`, `secondary`, `matematica`, `computacao`, `dados`, `fisica`, `background`) instead of ad-hoc hex values.
- Keep all user-facing copy in Brazilian Portuguese (`pt-BR`).
- Use `uv` for Python dependencies; never run global `pip install`.
- Never hand-edit `package-lock.json` / `uv.lock` or commit `.env*`, OAuth tokens (`token.json`), or service-account credentials.
- Run `npm run lint && npx tsc --noEmit` after TypeScript/Next.js changes.
