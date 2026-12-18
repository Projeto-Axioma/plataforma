# Guia Rápido — Deploy Gratuito da Fase 2 na Nuvem (Neon + Render + Vercel)

A arquitetura da Fase 2 foi preparada no padrão 12-Factor para rodar **localmente no `docker compose`** e subir sem alteração de código no conjunto gratuito:

- **Banco PostgreSQL:** [Neon](https://neon.tech) (plano Free, 0,5 GB, conexão SSL).
- **Backend FastAPI (`api/`):** [Render](https://render.com) (plano Free Web Service via `render.yaml`) ou Railway.
- **Frontend Next.js (`/`):** Vercel (`Projeto-Axioma/plataforma`, já ativo em `axioma-impatech.vercel.app`).

---

## Passo 1 — Criar o banco no Neon

1. Crie um projeto no Neon (região próxima à da API, ex.: US East / Ohio).
2. Copie a **Connection String** (`postgresql://...?sslmode=require`).
3. Não precisa converter o prefixo: a `api/` converte automaticamente `postgres://` e `postgresql://` para `postgresql+psycopg://` mantendo `sslmode=require`.

---

## Passo 2 — Publicar a API no Render

1. No painel do Render, selecione **New > Blueprint** e conecte o repositório `Projeto-Axioma/plataforma`.
2. O Render detectará o arquivo `render.yaml` na raiz (`axioma-api`, Docker em `api/Dockerfile`).
3. Preencha as variáveis marcadas como `sync: false`:
   - `DATABASE_URL`: string copiada do Neon.
   - `FRONTEND_URL`: `https://axioma-impatech.vercel.app` (ou o domínio oficial do IMPA Tech).
   - `ALLOWED_ORIGINS`: `https://axioma-impatech.vercel.app` (separar múltiplos domínios por vírgula, sem barra no final).
   - `ADM_EMAILS`: e-mails `@impatech.edu.br` autorizados como `ADM` (separados por vírgula).
   - `SUPERVISOR_EMAILS` / `MEMBRO_EMAILS`: listas iniciais opcionais.
   - `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI`: credencial Web do Google Cloud apontando para `https://<sua-api>.onrender.com/api/v1/auth/google/callback`.
   - `TEAM_FORM_ID`: opcional, liga a importação do formulário de perfis da página Equipe com a mesma conta de serviço de `GOOGLE_SERVICE_ACCOUNT_JSON_B64`. Configuração em [perfis-equipe.md](perfis-equipe.md#configuração).
4. Ao iniciar, o container executa `alembic upgrade head` automaticamente e aplica as migrations no Neon antes de subir o servidor.
5. Verifique `GET https://<sua-api>.onrender.com/health` → deve responder `{"status":"ok","database":"ok","env":"production"}`.

> **Observação:** em `APP_ENV=production`, a rota `/api/v1/auth/dev-login` retorna `404` automaticamente e os cookies usam `Secure=True; SameSite=None` para funcionar entre Vercel e Render.

---

## Passo 3 — Conectar a Vercel à API

1. No projeto da Vercel (`axioma-impatech`), acesse **Settings > Environment Variables**.
2. Adicione `NEXT_PUBLIC_API_URL` com a URL HTTPS da API no Render (`https://<sua-api>.onrender.com`, sem barra no final).
3. Dispare um redeploy na Vercel para que o frontend passe a apontar para a API em produção.
