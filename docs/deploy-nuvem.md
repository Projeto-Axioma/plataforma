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
   - `PUBLIC_API_URL`: opcional. Endereço público da API (`https://<sua-api>.onrender.com`, sem barra no final), mostrado na tela de chaves de API no trecho de configuração dos clientes MCP. Só vale `https://` (ou `http://` na máquina local), sem usuário e senha, consulta ou fragmento; um valor fora disso é ignorado com aviso no log. Sem valor, a tela usa o endereço do próprio site.
   - `OWNER_EMAILS`: **obrigatório.** Um ou mais e-mails `@impatech.edu.br` (separados por vírgula) das contas proprietárias: são `ADM` sempre e ficam protegidas contra rebaixamento e desativação por outro ADM. Com a lista vazia a API **não inicia** (o log mostra `OWNER_EMAILS precisa ter ao menos um e-mail`).
   - `ADM_EMAILS`: e-mails `@impatech.edu.br` autorizados como `ADM` (separados por vírgula).
   - `SUPERVISOR_EMAILS` / `MEMBRO_EMAILS`: listas iniciais opcionais.
   - `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI`: credencial Web do Google Cloud apontando para `https://<sua-api>.onrender.com/api/v1/auth/google/callback`.
   - `TEAM_FORM_ID`: opcional, liga a importação do formulário de perfis da página Equipe com a mesma conta de serviço de `GOOGLE_SERVICE_ACCOUNT_JSON_B64`. Configuração em [perfis-equipe.md](perfis-equipe.md#configuração).
4. Ao iniciar, o container executa `alembic upgrade head` automaticamente e aplica as migrations no Neon antes de subir o servidor.
5. Verifique `GET https://<sua-api>.onrender.com/health` → deve responder HTTP `200` com `"status":"ok"`.

> **Observação:** em `APP_ENV=production`, a rota `/api/v1/auth/dev-login` retorna `404` automaticamente e os cookies usam `Secure=True; SameSite=Lax` (o padrão, também fixado em `render.yaml`). `Lax` basta porque o navegador fala com a API pelo proxy `/api/backend` do próprio site na Vercel, então o cookie é do mesmo site e vale também no retorno do login com o Google. Não use `SameSite=None`: ele faria o navegador enviar o cookie de sessão também em requisições vindas de outros sites.
>
> **Login com o Google:** ele precisa começar no mesmo host de `FRONTEND_URL`. A API grava um cookie de vínculo no host em que a pessoa clicou em "Entrar com Google" e, na volta do Google, sempre conclui o login em `FRONTEND_URL`. Se o site for aberto por outro endereço (um segundo domínio de `ALLOWED_ORIGINS`, ou `127.0.0.1` em vez de `localhost` no desenvolvimento), o login termina em `erro=oauth_estado_invalido`. Divulgue e use só o endereço de `FRONTEND_URL` (ou redirecione os outros domínios para ele).

> **Chamada pelo celular:** o cadastro do celular de cada aluno vale só para o domínio de `FRONTEND_URL`. Mudar o domínio depois da primeira aula obriga a turma toda a cadastrar de novo ([chamada-pelo-celular.md](chamada-pelo-celular.md)).
>
> `APP_ENV` sem valor equivale a `production`. Para rodar a API fora do `docker compose` em desenvolvimento (por exemplo `uv run uvicorn` ou `alembic upgrade head` na sua máquina), defina `APP_ENV=development`; o `docker-compose.yml` já faz isso.

---

## Passo 3 — Conectar a Vercel à API

1. No projeto da Vercel (`axioma-impatech`), acesse **Settings > Environment Variables**.
2. Adicione `NEXT_PUBLIC_API_URL` com a URL HTTPS da API no Render (`https://<sua-api>.onrender.com`, sem barra no final).
3. Dispare um redeploy na Vercel para que o frontend passe a apontar para a API em produção.

---

## Voltar à versão anterior

Se a API nova não responder em `/health`, o Render descarta o deploy sozinho e mantém a versão que estava no ar. O passo a passo abaixo é para quando ela sobe e o problema aparece depois.

**API, no Render.** Se a versão nova tem migração, o botão **Rollback** não resolve: ele traz de volta também as variáveis de ambiente daquele deploy, e a versão antiga não inicia quando encontra no banco uma migração que não conhece (`Can't locate revision`).

1. Em **Environment**, crie `RUN_MIGRATIONS_ON_START` com o valor `false`.
2. Em **Manual Deploy > Deploy a specific commit**, informe o último commit da `main` antes do merge.
3. Com o problema corrigido, apague a variável antes de publicar a versão nova.

O banco não volta. A versão anterior funciona com ele porque as migrações novas só acrescentam colunas e tabelas: uma que apague ou renomeie algo impede essa volta.

**Site, na Vercel.** Em **Deployments**, use **Instant Rollback** para o deploy anterior. Enquanto ele estiver valendo, um merge na `main` não muda o site: para voltar ao normal, clique em **Manage** e promova o deploy novo.

---

## Quando alguém deixa a equipe

As listas `ADM_EMAILS`, `SUPERVISOR_EMAILS` e `MEMBRO_EMAILS` só **promovem** no login com o Google: tirar um e-mail delas não rebaixa uma conta que já existe. Para encerrar o acesso de quem saiu:

1. No Render, tire o e-mail das três listas (e de `OWNER_EMAILS`, se for o caso). Sem isso, o login seguinte com o Google devolveria à conta o perfil que a lista dá.
2. No painel, em **Administração**, **desative** a conta (ou rebaixe o perfil). A API revoga na hora todas as chaves `axm_` da pessoa e encerra as sessões abertas dela; reativar a conta depois não faz as chaves nem as sessões antigas voltarem. A trilha de auditoria (`admin.user_update`) registra quantas chaves foram revogadas.
3. Regras que o painel aplica: os perfis `ADM`, `SUPERVISOR` e `MEMBRO` só podem ser dados a contas que entraram com o Google institucional (se a pessoa nunca entrou, inclua o e-mail dela em `ADM_EMAILS`, `SUPERVISOR_EMAILS` ou `MEMBRO_EMAILS` e peça que entre com o Google: sem estar numa lista, o login é recusado); a API recusa rebaixar ou desativar a última conta `ADM` ativa; contas de `OWNER_EMAILS` não podem ser rebaixadas nem desativadas por outro ADM.
