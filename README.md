# Plataforma do Projeto Axioma

Plataforma web do **Projeto Axioma**, projeto de extensão do [IMPA Tech](https://impatech.edu.br) que apresenta conteúdos de matemática de nível universitário a estudantes do Rio de Janeiro. O repositório reúne o site público, a área logada da equipe e dos candidatos, a API e o servidor MCP.

- **Site público:** apresentação do projeto, cursos, equipe, processo seletivo, contato e aviso de privacidade (`/privacidade`).
- **Área logada (`/painel`):** inscrição e prova on-line, matrícula e envio de documentos, presença por QR Code, notas, listas e provas online, fórum de dúvidas das turmas, tarefas e horas de extensão, perfis da equipe, dashboard, auditoria e chaves de API.
- **API (`api/`):** FastAPI com PostgreSQL, perfis de acesso (ADM, SUPERVISOR, MEMBRO, ALUNO, PUBLICO) e trilha de auditoria.
- **Servidor MCP (`mcp/`):** `axioma-mcp`, que dá a agentes de IA acesso somente pela API, com chave pessoal revogável. Tem README próprio.

## Stack

| Parte | Tecnologias |
|---|---|
| Front-end (raiz) | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4 |
| API (`api/`) | Python, FastAPI, SQLAlchemy, Alembic, PostgreSQL, `uv` |
| MCP (`mcp/`) | Python, SDK oficial do Model Context Protocol, `httpx`, `uv` |
| Hospedagem | Vercel (site), Render (API em Docker), Neon (PostgreSQL) |

## Mapa de pastas

- `app/`: rotas do Next.js (páginas públicas, `painel/`, `app/api/`) e `globals.css` com os tokens do tema.
- `components/`, `config/`, `data/`, `lib/`, `types/`: componentes, configurações, conteúdos, cliente da API e tipos.
- `public/`: imagens e logos (`brand/`, `images/`) e `llms.txt`.
- `api/`: API FastAPI (`app/`), migrações (`alembic/`) e testes (`tests/`).
- `mcp/`: servidor MCP e seus testes.
- `scripts/`: sincronização de fotos do Drive, kill switch, varredura de segredos e geradores dos PDFs de tutorial e do mapa dos alunos.
- `tests/site/`: testes do site (proxy, CSP, robots e prova on-line).
- `docs/`: guias de deploy, integração com o Drive, [mapa dos alunos](docs/mapa-dos-alunos.md), [atividades online e fórum](docs/atividades-e-forum.md), [chamada pelo celular](docs/chamada-pelo-celular.md), [blog](docs/postulado.md) e segurança (`docs/seguranca/`).

## Como rodar localmente

Pré-requisitos: Node.js, [`uv`](https://docs.astral.sh/uv/) e, para o jeito mais simples, Docker.

### Tudo de uma vez (Docker)

```bash
docker compose up
```

Sobe o site em `http://localhost:5000`, a API em `http://localhost:5001` e o PostgreSQL em `127.0.0.1:5432`. O compose já liga o modo de desenvolvimento da API (`APP_ENV=development`, login de desenvolvimento). Para testar a imagem de produção do site, use o perfil `prod` (`docker compose --profile prod up web-prod`, porta 5002).

### Front-end

```bash
npm ci
npm run dev        # http://localhost:5000
```

O site fala com a API pelo proxy `/api/backend/api/v1/...`. A origem da API vem de `API_INTERNAL_URL` ou `NEXT_PUBLIC_API_URL` (padrão `http://localhost:5001`). Variáveis locais ficam em `.env.local`, que não é versionado.

### API

```bash
cd api
uv sync
# com um PostgreSQL acessível (por exemplo, o do docker compose):
APP_ENV=development DEV_AUTH_BYPASS=true \
DATABASE_URL="postgresql+psycopg://USUARIO:SENHA@localhost:5432/BANCO" \
  uv run alembic upgrade head
APP_ENV=development DEV_AUTH_BYPASS=true \
DATABASE_URL="postgresql+psycopg://USUARIO:SENHA@localhost:5432/BANCO" \
  uv run uvicorn app.main:app --port 5001 --reload
```

Os valores de `USUARIO`, `SENHA` e `BANCO` estão no `docker-compose.yml` (variáveis `POSTGRES_*`). Nunca use `DEV_AUTH_BYPASS=true` fora da máquina local.

### Servidor MCP

```bash
cd mcp
uv sync
AXIOMA_API_URL="http://localhost:5001" AXIOMA_API_KEY="axm_..." uv run axioma-mcp
```

A chave `axm_...` é gerada no painel, em `/painel/chaves`. Variáveis, modo somente leitura e configuração dos clientes estão em [`mcp/README.md`](mcp/README.md).

## Testes e verificações

```bash
# Front-end (na raiz)
npx tsc --noEmit
npm run lint
npm run test:scripts
node --experimental-strip-types --disable-warning=ExperimentalWarning \
  --disable-warning=MODULE_TYPELESS_PACKAGE_JSON --test "tests/site/*.test.mjs"
npm run build

# API e MCP
(cd api && uv run ruff check . && uv run pytest -q)
(cd mcp && uv run ruff check . && uv run pytest -q)
```

O CI (`.github/workflows/ci.yml`) roda essas mesmas verificações, mais a varredura de segredos e a auditoria de dependências.

## Deploy

- **Site:** Vercel, pelo workflow `.github/workflows/vercel-deploy.yml`.
- **API:** Render, a partir do `render.yaml` (Docker em `api/Dockerfile`; as migrações rodam ao iniciar).
- **Banco:** PostgreSQL no Neon.

Passo a passo, variáveis e verificações em [`docs/deploy-nuvem.md`](docs/deploy-nuvem.md). Os valores das variáveis ficam nos painéis de cada serviço, nunca no repositório.

## Segurança e privacidade

- Auditoria, regras de acesso, chaves MCP e resposta a incidente: [`docs/seguranca/`](docs/seguranca/).
- Documentos e dados pessoais da matrícula são visíveis só para a coordenação (perfil ADM).
- Não versione `.env*`, `token.json`, credenciais de conta de serviço nem chaves `axm_...`.
