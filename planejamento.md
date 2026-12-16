# Planejamento da Plataforma Digital — Projeto Axioma (IMPA Tech)

**Data:** 16 de dezembro de 2026  
**Escopo:** Evolução do site institucional para plataforma integrada (ciclo **2027.1+**)  
**Organização GitHub:** `https://github.com/Projeto-Axioma`  
**Repositórios:** `Projeto-Axioma/plataforma` (público) · `Projeto-Axioma/aulas` (privado)

> **Resumo Executivo:** Este documento consolida a arquitetura, os requisitos funcionais, a identidade visual, os controles de segurança e o roadmap em fases da Plataforma Digital do Projeto Axioma. O objetivo é unificar divulgação pública, consulta de notas e frequência por alunos, gestão operacional da equipe (presença, notas, tarefas e horas de extensão) e automação via API/MCP para agentes de IA — mantendo separação limpa entre código público, conteúdo acadêmico, dados estruturados (PostgreSQL) e arquivos colaborativos (Google Drive).

---

## 1. Visão Geral e Arquitetura das 4 Peças

A plataforma separa responsabilidades em quatro camadas complementares, evitando vazamento de dados pessoais no Git e eliminando a proliferação de planilhas duplicadas no Google Drive:

| Camada | Repositório / Serviço | Papel Oficial no Ecossistema | O que NÃO entra aqui |
| :--- | :--- | :--- | :--- |
| **Código e Plataforma** | `Projeto-Axioma/plataforma` *(público)* | Frontend (Next.js 16), API REST (FastAPI/Python), servidor MCP (`axioma-mcp`), migrações SQL, Docker e CI/CD. | Dados de alunos (PII), CPFs, termos assinados, `.env*` ou credenciais OAuth. |
| **Acervo Pedagógico** | `Projeto-Axioma/aulas` *(privado)* | 3 Cursos Extensivos (`Algebra`, `Analise`, `Geometria`) e 19 Minicursos (`README.md`, `Notas de Aulas/`, `Exercicios/`, `Testes/`). | Dados administrativos, planilhas de presença ou notas de alunos. |
| **Banco Relacional** | **PostgreSQL** | Fonte única de verdade para turmas, aulas, presenças, notas, tarefas, horas de extensão, usuários, auditoria e metadados (`drive_file_id`). | Binários pesados (PDFs escaneados, apresentações, fotos). |
| **Acervo de Arquivos** | **Google Drive** *(pasta do Axioma)* | Documentos colaborativos (Docs/Sheets/Slides), termos assinados em PDF, planilhas-espelho sincronizadas, identidade visual e fotos de eventos. | Controle de versão de código ou banco primário sem validação. |

### Estrutura Alvo no Monorepo `Projeto-Axioma/plataforma`

Para manter o desenvolvimento simples para a equipe universitária e facilitar o deploy único no servidor do IMPA Tech:

```text
Projeto-Axioma/plataforma/
├── app/                     # Frontend Next.js 16 (App Router) — raiz preservada
├── components/              # Componentes públicos e painéis autenticados
├── public/                  # Assets vetoriais oficiais (SVGs e ícones)
├── api/                     # Backend Python (FastAPI + uv + Alembic + pytest)
├── mcp/                     # Servidor MCP fino (FastMCP -> consome exclusivamente a API)
├── docs/                    # Guias operacionais (ex.: orientacoes-drive-nicholas)
├── docker-compose.yml       # Stack completa local e produção (Web + API + PostgreSQL)
├── planejamento.md          # Este planejamento (fonte editável)
└── PLANEJAMENTO.pdf         # Versão formatada na identidade visual
```

---

## 2. Identidade Visual, Homepage e Correções Imediatas (A.1–A.4)

A auditoria da pasta `Identidade Visual` no Drive (`Identidade Visual Base.pdf`, `Logo Colorido.png`, `Cores.svg`, `Escrita.svg`) frente ao código atual identificou desalinhamentos simples de corrigir com alto impacto visual.

### 2.1 Paleta Oficial e Tokens Tailwind v4 (`app/globals.css`)

| Token | Hex Oficial | Uso Recomendado | Ajuste Necessário no Site Atual |
| :--- | :--- | :--- | :--- |
| `--color-background` | `#efebe3` | Fundo bege-papel principal e header | Já correto; adotar também no `Navbar`. |
| `--color-primary` | `#519cab` | Ações principais, destaques e badges | Manter. |
| `--color-secondary` | `#335c67` | Títulos, cabeçalhos de tabela, rodapé | Manter. |
| `--color-alternative` | `#c3e7f1` | Superfícies suaves e destaques secundários | Manter. |
| `--color-computacao` | `#4f957e` | Acentos de área / status positivo | Corrigir de `#4f957d` para **`#4f957e`**. |
| `--color-dados` | `#e09f3e` | Alertas moderados / tags | Manter. |
| `--color-fisica` | `#9e2a2b` | Alertas críticos (evasão / segurança) | Manter. |
| `--color-navbar` | <del>`#315E7D`</del> | **Remover** (não existe na paleta oficial) | Trocar header para `#efebe3` com glassmorphism leve. |

### 2.2 Correções Aprovadas para a Fase 1

1. **Header (`components/Navbar.tsx`)**: substituir o fundo `#315E7D` (que compromete a leitura tanto da logo colorida quanto do `icon.svg` preto do IMPA Tech) por fundo claro no bege oficial (`bg-background/90 backdrop-blur-md border-b border-secondary/15`). Trocar `logo.png` pelos SVGs vetoriais oficiais (`Logo Colorido` + `Escrita`) e incluir navegação limpa para **Sobre**, **Cursos**, **Fotos**, **Área do Aluno** e **Área da Equipe**.
2. **Tipografia (`app/layout.tsx` e `app/globals.css`)**: remover o override `--font-sans: Arial, sans-serif;`, adotando uma dupla geométrica/editorial via `next/font/google` (`Plus Jakarta Sans` ou `Space Grotesk` para títulos + `Geist` para corpo + `Geist Mono` para códigos e notas).
3. **Alinhamento de Conteúdo, Acessibilidade e Lint**:

    - `app/layout.tsx`: corrigir `lang="en"` → `lang="pt-BR"`, atualizar `title` (*Projeto Axioma — IMPA Tech*), `description` real e favicon com o símbolo geométrico oficial.
    - Alinhar horário com o `Regulamento 2026.2.docx`: **sábados, das 8h30 às 12h30** (atualmente o site exibe *8h às 12h*).
    - Tornar o número de vagas parametrizável por edição/chamada (25 vagas no Regulamento 2026.2; hoje fixo em 40 no código) e incluir a orientação da **profª Cilene Rodrigues** junto à consultoria científica/pedagógica do **prof. Vinicius Ramos**.
    - Corrigir `components/StoryCarousel.tsx`: pausar auto-avanço no hover/foco, adicionar botões acessíveis e navegação por teclado, resolver a sobreposição `z-10` que bloqueia o clique no link `mailto:` em `Contact.tsx`, e sanar os 3 erros pré-existentes de ESLint.

4. **Homepage + Galeria de Fotos**: preservar a estrutura enxuta atual ("O que é o projeto?", como funciona, para quem é, inscrição, contato), elevando o polimento visual (padrão editorial) e adicionando seção/galeria dedicada para fotos de aulas, equipe e cerimônia de encerramento (alimentada a partir da pasta `04_Turmas/<YYYY.P>/04_Eventos_e_Fotos/` no Drive).

---

## 3. Autenticação, Perfis (RBAC) e Acesso dos Alunos (D.2)

### Decisão Recomendada para o MVP 2027.1: Opção 3 Endurecida

**Sim — manter código individual para os alunos e login completo (Google OAuth) para a equipe é a melhor decisão para o MVP.**

- **Por que funciona melhor agora:** alunos do ensino médio não precisam criar ou recuperar senhas aos sábados, dá continuidade ao modelo já validado em 2026.2 e reduz drasticamente a superfície de gerenciamento de contas de menores.
- **Regras obrigatórias de segurança para o código individual:**

    1. **Não-previsível:** código criptográfico aleatório (ex.: `AX-8K4M-9P2Q`, mais de 10¹² combinações — nunca sequencial, nunca CPF).
    2. **Armazenado como hash:** o PostgreSQL guarda apenas `access_code_hash` (SHA-256 com *pepper* ou Argon2); se o aluno perder, a coordenação gera um novo código em 1 clique.
    3. **Confirmação em 2º fator leve:** consulta exige o código individual + um dado de confirmação (ex.: data de nascimento ou e-mail cadastrado).
    4. **Proteção contra força bruta:** *rate limiting* na API (máx. 5 tentativas/minuto por IP) e sessão temporária via cookie `HttpOnly` após validação.
    5. **Evolução sem quebra (v2):** como o e-mail do aluno já existe na tabela `students`, o sistema poderá ativar *Magic Link* (login sem senha por e-mail) no futuro sem alterar o modelo de dados.

### Matriz de Perfis (RBAC)

| Perfil | Autenticação | Permissões |
| :--- | :--- | :--- |
| **`PUBLICO`** | Sem login | Homepage, galeria de fotos autorizadas, catálogo de ementas (`README.md` de `aulas`), regulamento e link/formulário de inscrição. |
| **`ALUNO`** | Código individual seguro + confirmação | Visualiza **apenas** suas próprias notas (por teste/questão), frequência (%), status de elegibilidade (75%), avisos, notas de aula e exercícios da turma; faz check-in via QR Code. |
| **`EQUIPE_PROFESSOR`** | Login Google OAuth (e-mail autorizado) | Lança presença (1-toque e QR), lança/importa notas, vê alertas de evasão (2 faltas seguidas), gerencia tarefas da equipe e registra horas de extensão. |
| **`COORDENACAO`** | Login Google OAuth (`role = admin`) | Tudo do perfil anterior + gestão de turmas, ativação/desativação de membros da equipe, exportações CIE/catraca, regeneração de códigos, gestão de chaves MCP e visualização de `audit_logs`. |

---

## 4. Módulos Funcionais da Plataforma

### 4.1 Logística de Presença Híbrida (B.1 + D.3)

Projetada para ser executada em menos de 1 minuto no sábado de manhã, suportando **ambos os modos** no mesmo fluxo:

- **Modo 1 — Chamada Rápida 1-Toque (Celular do Monitor/Professor):** abre a aula do sábado → lista alfabética da turma com alternância rápida (`Presente` / `Falta` / `Justificada`). Funciona mesmo quando o aluno está sem celular ou internet.
- **Modo 2 — Check-in por QR Code Rotativo:** o monitor ativa o QR Code da aula (projetado na tela, com token rotativo válido apenas durante a janela da aula). O aluno escaneia, valida com seu código individual (salvo no navegador após o 1º uso) e aparece imediatamente marcado na tela do monitor, que apenas confere e fecha a chamada.
- **Alerta Automático de Evasão (Prioridade #4 do Relatório 2026.2):** ao fechar a chamada, a API identifica automaticamente alunos com **2 sábados seguidos de falta** e destaca no painel de acompanhamento (com botão de 1 clique para criar tarefa de contato com o aluno/responsável).
- **Régua de 75% e Espelho no Drive:** cálculo contínuo da frequência por turma (Minicursos e Cursos Longos) e sincronização automática com uma planilha única padronizada no Drive.

### 4.2 Notas e Integração Bidirecional com Google Sheets (B.2 + D.4)

- **Dois formatos nativos:**
  - **Minicursos:** Testes (`T1..T4` + `2ª chamada`) com suporte a **nota total e nota por questão** (em JSON estruturado) + apresentações + cálculo automático da nota final.
  - **Cursos Longos:** Listas (`Lista 1..N` + extra) + provas + média automática.
- **Fonte principal no PostgreSQL com edição manual assistida no Sheets:**
  - *Site → Google Sheets:* ao salvar no site (ou via botão **Sincronizar Drive**), a API atualiza a Google Sheet padronizada da turma no Drive — garantindo à coordenação e à CIE uma cópia sempre limpa.
  - *Google Sheets → Site (edição manual):* professores que precisarem lançar/corrigir em massa na planilha acionam **Importar da Planilha** no site; a API exibe uma **pré-visualização de diff** (células alteradas) para confirmação antes de gravar no PostgreSQL, evitando conflitos silenciosos.
- **Portal do Aluno:** visualização clara das notas por teste/questão, acesso ao gabarito comentado (quando liberado pelo professor), frequência atual e indicação de elegibilidade ao comprovante/certificado (com opção de incluir CR, conforme Seção 7 do Regulamento).

### 4.3 Gestão da Equipe: Tarefas, Prazos e Horas de Extensão (B.3)

Atende à Prioridade #8 do relatório (*rigor com prazos*) e elimina o controle fragmentado da planilha de horas:

- **Quadro de Tarefas (Lista / Kanban):** título, categoria (`Aulas/Ementas`, `Avaliações`, `Captação/Divulgação`, `Administrativo/CIE`, `Tech/Plataforma`, `Acompanhamento`), responsável(is), prazo, status (`A fazer`, `Em andamento`, `Revisão`, `Concluído`) e link opcional para Drive ou Issue do GitHub.
- **Registro Integrado de Horas de Extensão:** ao concluir uma tarefa ou registrar aula/monitoria/reunião, o membro informa as horas dedicadas no mesmo fluxo. O painel agrega automaticamente por participante, categoria e período, gerando a exportação padronizada para a secretaria do IMPA Tech.
- **Gestão de Rotatividade Semestral:** membros que saem do projeto passam para `active = false` — perdem acesso imediatamente, mas todo o histórico de aulas, tarefas e horas permanece íntegro para relatórios institucionais.

### 4.4 Integração com `Projeto-Axioma/aulas` (C.3 + D.1)

A API consome `Projeto-Axioma/aulas` via GitHub API (token institucional somente leitura no backend, com cache):

- **Catálogo Público de Cursos:** lê automaticamente os `README.md` dos **3 Cursos Extensivos** e **19 Minicursos**, exibindo ementas, pré-requisitos, objetivos e referências direto no site sem duplicar conteúdo.
- **Área do Aluno / Equipe:** disponibiliza `Notas de Aulas/` e `Exercicios/` vinculados a cada turma ativa.
- **Controle de Provas (`Testes/`):** arquivos de provas e gabaritos permanecem bloqueados para alunos até liberação explícita por data/professor na plataforma.

### 4.5 Ecossistema de IA: API REST + Servidor MCP (`axioma-mcp`) (B.4)

Alinhado à meta de 2027 do relatório (*automação com agentes de IA*):

- **Núcleo em FastAPI (Python + `uv`):** contratos OpenAPI documentados e schemas Pydantic v2 fechados (`extra="forbid"`). Tanto o frontend Next.js quanto automações externas consomem a mesma API.
- **Servidor MCP fino (`mcp/`, usando `FastMCP`):** conecta-se **exclusivamente à API REST** (nunca direto ao PostgreSQL), permitindo que membros da equipe usem seus próprios agentes (Claude, Antigravity, Codex) para operar o ecossistema com segurança.
- **Ferramentas MCP previstas:** `listar_alertas_evasao`, `resumo_frequencia_turma`, `resumo_notas_turma`, `listar_tarefas_equipe`, `criar_ou_atualizar_tarefa`, `registrar_horas_extensao`, `atualizar_captacao_escola` e `listar_elegiveis_certificado`.
- **Governança para Agentes:** API Key pessoal e revogável por membro (herdando exatamente seu perfil RBAC), registro obrigatório em `audit_logs`, bloqueio de exportação em massa de PII/CPFs via MCP e confirmação humana para mutações em lote.

---

## 5. Modelo de Dados Inicial (PostgreSQL)

| Tabela | Principais Campos | Finalidade |
| :--- | :--- | :--- |
| `editions` | `id`, `code` (`2027.1`), `start_date`, `end_date`, `vacancies`, `status` | Controle por período letivo e parâmetros da chamada. |
| `courses` | `id`, `edition_id`, `kind` (`minicurso`/`extensivo`), `title`, `github_path` | Liga cada turma ao seu conteúdo em `Projeto-Axioma/aulas`. |
| `sessions` | `id`, `course_id`, `date`, `topic`, `qr_token_hash`, `qr_expires_at` | Aulas de sábado e janela ativa de check-in por QR Code. |
| `students` | `id`, `full_name`, `email`, `school`, `grade_level`, `access_code_hash`, `retention_until` | Cadastro enxuto de alunos com retenção de 5 anos. |
| `enrollments` | `id`, `student_id`, `course_id`, `status`, `term_status`, `include_cr_in_certificate` | Vínculo aluno–curso, status do termo e preferência de comprovante. |
| `attendance_records` | `id`, `session_id`, `student_id`, `status`, `method` (`manual`/`qr`), `recorded_by` | Presenças com rastreabilidade e base para alerta de 2 faltas. |
| `assessments` | `id`, `course_id`, `title`, `kind` (`teste`/`lista`/`apresentacao`), `weight`, `answer_key_released` | Estrutura flexível para Minicursos e Cursos Longos. |
| `grades` | `id`, `assessment_id`, `student_id`, `score`, `question_scores` (`JSONB`), `updated_by` | Notas totais e detalhamento por questão. |
| `team_members` | `id`, `full_name`, `email`, `role`, `active`, `api_key_hash` | Equipe IMPA Tech com controle de rotatividade e chaves MCP. |
| `tasks` | `id`, `edition_id`, `title`, `category`, `assignee_id`, `due_date`, `status`, `external_url` | Quadro de tarefas e prazos da equipe. |
| `extension_hours` | `id`, `member_id`, `edition_id`, `task_id`, `category`, `hours`, `activity_date`, `notes` | Lançamento integrado de horas de extensão. |
| `drive_sync_links` | `id`, `entity_type`, `entity_id`, `drive_file_id`, `last_synced_at`, `last_sync_status` | Ponteiros para planilhas-espelho e pastas no Drive. |
| `audit_logs` | `id`, `actor_id`, `channel` (`web`/`mcp`/`sync`), `action`, `target`, `created_at` | Trilha de auditoria de operações administrativas e de agentes. |

---

## 6. Segurança, Privacidade e Conformidade (B.6)

O `Regulamento 2026.2.docx` (Seção 8) estabelece confidencialidade institucional e **apagamento completo dos dados pessoais após 5 anos**. Como o projeto lida com **menores de idade**, estas regras são inegociáveis desde o MVP:

1. **Zero PII no GitHub:** nenhum dado de aluno, planilha de notas/presença, CPF, termo assinado ou `.env*` pode entrar em `Projeto-Axioma/plataforma` ou `Projeto-Axioma/aulas`. Ativar *Secret Scanning* e *Push Protection* na Org.
2. **Minimização de CPF e Termos:** evitar guardar CPF no banco da plataforma (manter apenas no fluxo administrativo restrito da CIE/Drive quando exigido; se algum dia armazenado, criptografia em repouso e acesso exclusivo `COORDENACAO`). PDFs de termos assinados ficam exclusivamente na pasta restrita `01_Administrativo/` do Drive, jamais em URLs públicas.
3. **Retenção de 5 Anos:** todo registro de aluno recebe `retention_until = fim_da_edicao + 5 anos`, permitindo rotina anual de anonimização/expurgo em conformidade com o Regulamento.
4. **Segurança da API e MCP:** RBAC validado em toda rota, HTTPS obrigatório, CORS restrito aos domínios oficiais, *rate limiting* em rotas públicas/código individual, validação de *path traversal* em arquivos e bloqueio de leitura em massa de PII via MCP.

---

## 7. Organização do Google Drive (B.5)

O trabalho de reorganização iniciado pelo Nicholas em `plano-reorganizacao-drive-axioma.docx` (17/10/2026) será continuado de forma incremental (sem refazer do zero), evoluindo para uma árvore fixa que conversa diretamente com a plataforma:

```text
Drive Projeto Axioma/
├── 00_Institucional/             # Relatórios anuais, ofícios, regulamentos oficiais
├── 01_Identidade_Visual/         # Logos (SVG/PNG), paleta, apresentações-base, cartazes
├── 02_Divulgacao_e_Captacao/     # Captação de escolas/ONGs, modelos de e-mail
├── 03_Equipe_e_Horas/            # Horas de extensão por período, atas, formulários da equipe
├── 04_Turmas/
│   ├── 2025.2_Piloto/
│   ├── 2026.1/
│   ├── 2026.2/
│   └── 2027.1/                   # Padrão único para todas as próximas edições:
│       ├── 01_Administrativo/    # Restrito à coordenação: termos, catraca, certificados CIE
│       ├── 02_Minicursos/        # Planilha-espelho de presença e notas, cronograma
│       ├── 03_Cursos_Longos/     # Planilha-espelho de presença e notas, cronograma
│       └── 04_Eventos_e_Fotos/   # Aula Magna, Cerimônia de Encerramento, fotos para o site
└── 99_Arquivo_e_Revisar/         # Planejamento 2025 + itens pendentes de decisão com Theo
```

> **Guia dedicado para execução:** Todas as movimentações pendentes (Parte B original + duplicatas novas pós-17/10/2026) e o checklist de permissões/segurança estão detalhados no documento independente **`docs/orientacoes-drive-nicholas.md`** (e **`docs/orientacoes-drive-nicholas.pdf`**) para repasse direto ao Nicholas.

---

## 8. Hospedagem, Testes Gratuitos e Migração para o IMPA Tech (C.1 + D.5)

A infraestrutura foi desenhada com **portabilidade total (zero vendor lock-in)**: tudo roda igual na sua máquina, em testes gratuitos na nuvem e, posteriormente, no servidor institucional do IMPA Tech.

| Ambiente | Frontend (Next.js) | API (FastAPI) | Banco (PostgreSQL) | Custo |
| :--- | :--- | :--- | :--- | :--- |
| **1. Local (seu notebook)** | `docker compose up` (ou `npm run dev`) | `docker compose up` (`uv run`) | Container PostgreSQL local | R$ 0 |
| **2. Staging / Testes na Nuvem** *(antes do servidor IMPA Tech)* | **Vercel Hobby via GitHub Actions** *(contorna bloqueio de Org)* ou **Cloudflare Pages** | **Render** (free tier) ou **Koyeb** | **Neon** ou **Supabase** (free tier) | R$ 0 |
| **3. Produção (IMPA Tech)** | Container Docker (`docker-compose.yml`) | Container Docker (`docker-compose.yml`) | PostgreSQL local/gerenciado no servidor + backup diário | Domínio/infra IMPA Tech |

> **Nota sobre Vercel + GitHub Org:** Como `Projeto-Axioma/plataforma` pertence a uma GitHub Organization, o deploy automático via GitHub App na Vercel Hobby pede plano pago. Usaremos um workflow simples de **GitHub Actions** (`vercel deploy --prebuilt` via token) — ou **Cloudflare Pages** se preferirem zero configuração de token — garantindo previews gratuitos a cada commit.

---

## 9. Roadmap em Fases e Matriz para Validação com o Theo

### Fases de Entrega

- **Fase 0 — Fundação, Drive e Preview:** Nicholas executa `docs/orientacoes-drive-nicholas.pdf` (com permissão de Gerente de conteúdo); configuramos `docker-compose.yml`, CI (lint/typecheck/testes) e preview deploy gratuito na nuvem; Theo valida quais itens da Fase 4 fazem sentido automatizar.
- **Fase 1 — Identidade Visual, Homepage & Catálogo `aulas`:** aplicamos todas as melhorias A.1–A.4 (header bege `#efebe3`, SVGs oficiais, tipografia, correções de horário/vagas/carrossel/ESLint), adicionamos a galeria de fotos e conectamos o catálogo público de ementas de `Projeto-Axioma/aulas`.
- **Fase 2 — MVP Operacional 2027.1:** subimos PostgreSQL + FastAPI + Login Google da equipe + Código Individual Seguro dos alunos + **Presença Híbrida (1-toque + QR + alerta 2 faltas)** + **Notas (Minicursos & Cursos Longos + sync bidirecional com Google Sheets)**.
- **Fase 3 — Gestão da Equipe, Horas & Ecossistema MCP:** entregamos a aba de Tarefas/Prazos integrada ao registro de Horas de Extensão, exportações padronizadas (catraca e elegíveis CIE) e o servidor **`axioma-mcp`** para os agentes da equipe.
- **Fase 4 — Expansão 2027+ (sob validação do Theo):** módulos adicionais conforme prioridade da coordenação.

### Matriz de Decisão para Revisão com o Theo

| Processo Hoje no Drive | Recomendação | Fase Prevista |
| :--- | :--- | :--- |
| Chamada e presença (Minicursos + Cursos Longos) + alerta 2 faltas | **Automatizar (prioridade máxima)** | Fase 2 (MVP) |
| Notas (testes por questão + listas) + portal do aluno + sync Sheets | **Automatizar (prioridade máxima)** | Fase 2 (MVP) |
| Catálogo de ementas e materiais (`Projeto-Axioma/aulas`) | **Automatizar (leitura direta do GitHub)** | Fase 1 / Fase 2 |
| Tarefas/prazos da equipe + Horas de Extensão | **Automatizar (integrado no painel da equipe)** | Fase 3 |
| Lista de elegíveis a certificado (75% + nota) e liberação de catraca | **Automatizar (exportação pronta para CIE)** | Fase 3 |
| Automação com agentes de IA (`axioma-mcp`) | **Automatizar (via API + tokens pessoais)** | Fase 3 |
| Inscrições online + geração de Termo em PDF + upload de termos | **Avaliar com Theo** (ou manter Forms em 2027.1) | Fase 4 |
| Formulários semanais/feedbacks com QR Code por disciplina | **Avaliar com Theo** | Fase 4 |
| Mini-CRM de captação das 49 escolas + templates de e-mail | **Avaliar com Theo** | Fase 4 |
| Acompanhamento de egressos + dashboard do relatório anual | **Avaliar com Theo** | Fase 4 |
| RSVP e liberação da Cerimônia de Encerramento | **Avaliar com Theo** | Fase 4 |

---

## 10. Marco Final Pós-Implementação (Tutoriais Oficiais)

> **Requisito registrado (executar somente após toda a plataforma estar aplicada e validada):**  
> Ao concluir a implementação, serão produzidos e publicados na **raiz do repositório `Projeto-Axioma/plataforma`**, seguindo integralmente a identidade visual oficial do Projeto Axioma, dois documentos em PDF:
>
> 1. **`TUTORIAL_SITE.pdf`** — Manual ilustrado passo a passo de uso da plataforma para visitantes, alunos, professores/monitores e coordenação.
> 2. **`TUTORIAL_AGENTES_MCP.pdf`** — Guia separado e prático para membros da equipe conectarem seus agentes de IA (Claude, Antigravity, Codex) à API e ao servidor `axioma-mcp`, incluindo geração de token, exemplos de comandos e regras de segurança.
