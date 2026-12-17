# Planejamento da Plataforma Digital — Projeto Axioma (IMPA Tech)

**Data:** 16 de dezembro de 2026  
**Escopo:** Evolução do site institucional para plataforma integrada (ciclo **2027.1+**)  
**Organização GitHub:** `https://github.com/Projeto-Axioma`  
**Repositórios:** `Projeto-Axioma/plataforma` (público) · `Projeto-Axioma/aulas` (privado)

> **Resumo Executivo:** Este documento consolida a arquitetura, os requisitos funcionais, a identidade visual, os controles de segurança e o roadmap em fases da Plataforma Digital do Projeto Axioma. O objetivo é unificar divulgação pública, seleção e matrícula, consulta de notas e frequência por alunos, acompanhamento das edições pela supervisão e gestão operacional da equipe (presença, notas, tarefas e horas de extensão) e automação via API/MCP para agentes de IA — mantendo separação limpa entre código público, conteúdo acadêmico, dados estruturados (PostgreSQL) e arquivos colaborativos (Google Drive).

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

1. **Header (`components/Navbar.tsx`)**: substituir o fundo `#315E7D` (que compromete a leitura tanto da logo colorida quanto do `icon.svg` preto do IMPA Tech) por fundo claro no bege oficial (`bg-background/90 backdrop-blur-md border-b border-secondary/15`). Trocar `logo.png` pelos SVGs vetoriais oficiais (`Logo Colorido` + `Escrita`) e manter a navegação da página pública focada na apresentação do Axioma.
2. **Tipografia (`app/layout.tsx` e `app/globals.css`)**: remover o override `--font-sans: Arial, sans-serif;`, adotando uma dupla geométrica/editorial via `next/font/google` (`Plus Jakarta Sans` ou `Space Grotesk` para títulos + `Geist` para corpo + `Geist Mono` para códigos e notas).
3. **Alinhamento de Conteúdo, Acessibilidade e Lint**:

    - `app/layout.tsx`: corrigir `lang="en"` → `lang="pt-BR"`, atualizar `title` (*Projeto Axioma — IMPA Tech*), `description` real e favicon com o símbolo geométrico oficial.
    - Atualizar o horário exibido quando as informações da edição estiverem disponíveis.
    - Tornar o número de vagas parametrizável por edição e incluir a orientação da **profª Cilene Rodrigues** junto à consultoria científica/pedagógica do **prof. Vinicius Ramos**.
    - Verificar a acessibilidade da navegação e dos links de contato e executar o lint.

4. **Página pública de divulgação.** Apresentar o que é o Axioma, como funciona, para quem é e como entrar em contato. Incluir inscrição quando estiver aberta e fotos aprovadas para divulgação.

---

## 3. Perfis, Processo Seletivo e Acesso dos Alunos (D.2)

ADM, supervisores e membros entram com Google OAuth vinculado ao e-mail institucional autorizado do IMPA Tech. Candidatos usam uma conta do site para participar do processo seletivo. Após a matrícula confirmada, a mesma conta recebe acesso à área do aluno. O método de autenticação para candidatos, alunos e ex-alunos será definido com o fluxo de conta e verificação de identidade.

### Matriz de Perfis (RBAC)

| Perfil | Quem entra | Autenticação | Permissões no MVP |
| :--- | :--- | :--- | :--- |
| **ADM** (`ADM`) | Theo e Bandeira | Google OAuth com e-mail institucional autorizado | Configura a plataforma, cria turmas e administra perfis e contas. Pode operar turmas, seleção e matrículas e acessar exportações autorizadas, gestão de chaves MCP e auditoria. |
| **Supervisor do projeto** (`SUPERVISOR`) | Cilene, Vinicius, Beraldo e Carolina | Google OAuth com e-mail institucional autorizado | Consulta rápida a um dashboard com dados consolidados e resultados finais do projeto, com visão da edição atual e do histórico. Pode usar o MCP para as mesmas consultas. |
| **Membro do projeto** (`MEMBRO`) | Professores e demais membros ativos do Axioma | Google OAuth com e-mail institucional autorizado | Opera as turmas, a presença, as notas, os materiais e as rotinas da equipe. Membros autorizados para a organização burocrática podem aprovar termos. A criação de turmas e a configuração da plataforma ficam com ADM. O escopo para certificados e outros dados sigilosos será detalhado depois. |
| **Aluno** (`ALUNO`) | Estudantes aprovados com matrícula confirmada em turma ativa | Conta do site com acesso de aluno | Consulta as próprias notas por avaliação e questão, frequência, elegibilidade, avisos e materiais liberados da turma. Faz check-in por QR. |
| **Público** (`PUBLICO`) | Candidatos, ex-alunos e demais visitantes | Navegação pública livre. Conta para seleção e verificação de identidade para documentos antigos. | Acessa homepage, galeria autorizada, catálogo e regulamento. Candidatos acompanham seleção e matrícula. Ex-alunos recuperam seus próprios certificados e comprovantes já disponibilizados pelo IMPA Tech em fluxo no site. |

Os dashboards de supervisão e da equipe podem apresentar indicadores diferentes. Os indicadores, filtros e recortes de cada painel serão especificados posteriormente. O dashboard de supervisão é de consulta. O mesmo escopo vale para o MCP.

### Processo seletivo e matrícula de alunos

1. Candidatos a aluno se inscrevem no site e fazem a prova de seleção no próprio site. O formato padrão é de questões objetivas de múltipla escolha, com apresentação semelhante à do ENEM e dificuldade mais alta. Questões discursivas com envio de foto ficam como possibilidade posterior.
2. O site recebe as respostas, corrige as questões objetivas, calcula e registra as notas e aplica a aprovação. A equipe acompanha a lista interna de resultados.
3. Os aprovados são chamados para matrícula. Em caso de empate no corte, o projeto pode convocar os dois candidatos e aceitar uma vaga a mais. A operação da lista de espera fica para depois.
4. Com a matrícula confirmada, a conta do candidato recebe o perfil `ALUNO` e acesso à turma.

A conta de ex-aluno passa ao perfil público após o encerramento do vínculo. O fluxo de recuperação no site verifica a identidade antes de disponibilizar os documentos já disponibilizados pelo IMPA Tech e vinculados ao próprio ex-aluno.

Vagas e demais parâmetros da edição serão preenchidos conforme forem definidos. A seleção de voluntários ou professores do IMPA Tech é uma possibilidade de expansão futura.

---

## 4. Módulos Funcionais da Plataforma

### 4.1 Logística de Presença Híbrida (B.1 + D.3)

Projetada para ser executada em menos de 1 minuto no sábado de manhã, suportando **ambos os modos** no mesmo fluxo:

- **Modo 1 — Chamada Rápida 1-Toque (Celular do Monitor/Professor):** abre a aula do sábado → lista alfabética da turma com alternância rápida (`Presente` / `Falta` / `Justificada`). Funciona mesmo quando o aluno está sem celular ou internet.
- **Modo 2 — Check-in por QR Code Rotativo:** o monitor ativa o QR Code da aula (projetado na tela, com token rotativo válido apenas durante a janela da aula). O aluno escaneia, confirma o check-in com a sessão da conta de aluno e aparece imediatamente marcado na tela do monitor, que apenas confere e fecha a chamada.
- **Alerta Automático de Evasão (Prioridade #4 do Relatório 2026.2):** ao fechar a chamada, a API identifica automaticamente alunos com **2 sábados seguidos de falta** e destaca no painel de acompanhamento (com botão de 1 clique para criar tarefa de contato com o aluno/responsável).
- **Régua de 75% e Espelho no Drive:** cálculo contínuo da frequência por turma (Minicursos e Cursos Longos) e sincronização automática com uma planilha única padronizada no Drive.

### 4.2 Notas e Integração Bidirecional com Google Sheets (B.2 + D.4)

- **Dois formatos nativos:**
  - **Minicursos:** Testes (`T1..T4` + `2ª chamada`) com suporte a **nota total e nota por questão** (em JSON estruturado) + apresentações + cálculo automático da nota final.
  - **Cursos Longos:** Listas (`Lista 1..N` + extra) + provas + média automática.
- **Fonte principal no PostgreSQL com edição manual assistida no Sheets:**
  - *Site → Google Sheets:* ao salvar no site (ou via botão **Sincronizar Drive**), a API atualiza a planilha padronizada e restrita da turma no Drive.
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

### 4.5 Certificados, Captação, Eventos e Relatório Institucional

- **Certificados e comprovantes.** O Axioma calcula a elegibilidade, sinaliza pendências e prepara uma exportação restrita com os campos exigidos pelo IMPA Tech. O IMPA Tech emite os documentos e define o procedimento de validação. O portal disponibiliza documentos já emitidos quando o IMPA Tech os fornecer, com verificação de identidade para alunos e ex-alunos. Carolina e Beraldo são as referências no IMPA Tech para alinhar os dados de que o setor precisa para emitir os documentos.
- **Captação de escolas e ONGs.** Cadastro interno de instituições e contatos, com inclusão, atualização e histórico de captação por edição. A comunicação externa fica com a Coordenação de Extensão. O escopo da plataforma é manter a base de contatos atualizada.
- **Eventos.** A equipe cria e publica eventos no site, com data, local, público e período de inscrição ou confirmação. O painel consolida as confirmações e a previsão de público. Quando houver controle de entrada, a equipe pode preparar uma lista restrita com os campos autorizados.
- **Relatório institucional anual.** A coordenação redige e revisa o relatório. O dashboard consolida dados da edição atual e das anteriores e exporta os indicadores que servirão de insumo. A definição de indicadores fica para o detalhamento dos dashboards.

### 4.6 Ecossistema de IA: API REST + Servidor MCP (`axioma-mcp`) (B.4)

Alinhado à meta de 2027 do relatório (*automação com agentes de IA*):

- **Núcleo em FastAPI (Python + `uv`):** contratos OpenAPI documentados e schemas Pydantic v2 fechados (`extra="forbid"`). Tanto o frontend Next.js quanto automações externas consomem a mesma API.
- **Servidor MCP fino (`mcp/`, usando `FastMCP`):** conecta-se **exclusivamente à API REST** (nunca direto ao PostgreSQL), permitindo que ADM, professores e supervisores usem seus agentes (Claude, Antigravity, Codex). Para supervisores, o dashboard é o canal principal.
- **Ferramentas MCP previstas:** `listar_alertas_evasao`, `resumo_frequencia_turma`, `resumo_notas_turma`, `listar_tarefas_equipe`, `criar_ou_atualizar_tarefa`, `registrar_horas_extensao` e `listar_elegiveis_certificado`. A ferramenta `atualizar_captacao_escola` depende do cadastro de captação e segue as permissões de edição da base.
- **Governança para Agentes:** API Key pessoal e revogável com o mesmo perfil e escopo da conta. Supervisores acessam apenas consultas de dados consolidados e resultados finais. As operações ficam em `audit_logs`. Exportações em massa de PII/CPFs são bloqueadas e mutações em lote exigem confirmação humana.

---

## 5. Modelo de Dados Inicial (PostgreSQL)

O processo seletivo precisa registrar a conta do candidato, a inscrição por edição, as questões, as respostas, as notas, a classificação, as convocações e a confirmação da matrícula. O vínculo entre a conta e os registros acadêmicos também permite localizar os comprovantes do ex-aluno após a verificação de identidade. O esquema dessa parte será detalhado com as regras da edição.

| Tabela | Principais Campos | Finalidade |
| :--- | :--- | :--- |
| `editions` | `id`, `code` (`2027.1`), `start_date`, `end_date`, `vacancies`, `status` | Controle por período letivo e parâmetros da chamada. |
| `courses` | `id`, `edition_id`, `kind` (`minicurso`/`extensivo`), `title`, `github_path` | Liga cada turma ao seu conteúdo em `Projeto-Axioma/aulas`. |
| `sessions` | `id`, `course_id`, `date`, `topic`, `qr_token_hash`, `qr_expires_at` | Aulas de sábado e janela ativa de check-in por QR Code. |
| `students` | `id`, `full_name`, `email`, `school`, `grade_level`, `retention_until` | Cadastro enxuto de alunos com controle de retenção. |
| `enrollments` | `id`, `student_id`, `course_id`, `status`, `term_status`, `include_cr_in_certificate` | Vínculo do aluno aprovado com a turma, status do termo e preferência de comprovante. |
| `attendance_records` | `id`, `session_id`, `student_id`, `status`, `method` (`manual`/`qr`), `recorded_by` | Presenças com rastreabilidade e base para alerta de 2 faltas. |
| `assessments` | `id`, `course_id`, `title`, `kind` (`teste`/`lista`/`apresentacao`), `weight`, `answer_key_released` | Estrutura flexível para Minicursos e Cursos Longos. |
| `grades` | `id`, `assessment_id`, `student_id`, `score`, `question_scores` (`JSONB`), `updated_by` | Notas totais e detalhamento por questão. |
| `team_members` | `id`, `full_name`, `email`, `role`, `active`, `api_key_hash` | Contas internas de ADM, supervisores e membros, com status de acesso e chaves MCP. |
| `tasks` | `id`, `edition_id`, `title`, `category`, `assignee_id`, `due_date`, `status`, `external_url` | Quadro de tarefas e prazos da equipe. |
| `extension_hours` | `id`, `member_id`, `edition_id`, `task_id`, `category`, `hours`, `activity_date`, `notes` | Lançamento integrado de horas de extensão. |
| `drive_sync_links` | `id`, `entity_type`, `entity_id`, `drive_file_id`, `last_synced_at`, `last_sync_status` | Ponteiros para planilhas-espelho e pastas no Drive. |
| `audit_logs` | `id`, `actor_id`, `channel` (`web`/`mcp`/`sync`), `action`, `target`, `created_at` | Trilha de auditoria de operações administrativas e de agentes. |

---

## 6. Segurança, Privacidade e Conformidade (B.6)

O projeto lida com dados pessoais, inclusive de menores de idade. Os controles de acesso e sigilo se aplicam desde o primeiro uso de dados reais.

1. **Zero PII no GitHub:** nenhum dado de aluno, planilha de notas/presença, CPF, termo assinado ou `.env*` pode entrar em `Projeto-Axioma/plataforma` ou `Projeto-Axioma/aulas`. Ativar *Secret Scanning* e *Push Protection* na Org.
2. **Minimização de dados.** O banco da plataforma guarda o status do termo e uma referência interna de acesso restrito. O documento e os dados exigidos para a autorização ficam no armazenamento institucional dedicado. CPF, quando exigido, fica no fluxo administrativo restrito do IMPA Tech.
3. **Retenção de dados.** Manter o prazo de guarda parametrizável. A referência de cinco anos usada na edição 2026.2 fica registrada para revisão posterior por categoria de dado.
4. **Segurança da API e MCP:** RBAC validado em toda rota, HTTPS obrigatório, CORS restrito aos domínios oficiais, *rate limiting* em rotas públicas e de autenticação, validação de *path traversal* em arquivos e bloqueio de leitura em massa de PII via MCP.

---

### Termos de autorização e lista de catraca

- **Armazenamento e acesso.** Guardar os termos assinados em área institucional dedicada com acesso limitado. Restringir o compartilhamento externo e por link e conferir os gestores do Drive, as permissões herdadas e as contas de integração. A conta da automação recebe apenas os acessos necessários ao destino. Membros da organização burocrática autorizados para esse fluxo podem consultar e aprovar termos. A permissão fica restrita aos documentos necessários, com registro das aprovações. O candidato pode enviar o próprio termo na matrícula, após verificação da sessão e do vínculo com o processo.
- **Trânsito, cópias e auditoria.** Exigir comunicação criptografada e armazenamento institucional criptografado. Validar tipo e tamanho do arquivo recebido. O termo e o identificador de armazenamento ficam fora de URLs públicas, exportações, GitHub, MCP, prévias e logs de aplicação. A auditoria registra quem fez o quê e quando, sem conteúdo do termo. A lista da catraca é um fluxo administrativo próprio. A exportação pode ser entregue depois da seleção e da consolidação dos dados da turma, com os campos exigidos para liberação de entrada.
- **Liberação.** Habilitar o envio pelo site após testar com documentos fictícios a separação entre contas, o bloqueio de acesso anônimo, a ausência de cópia em destinos públicos e a configuração real de compartilhamento do Drive. Se a configuração sair do padrão autorizado, interromper novos arquivamentos até a revisão.

## 7. Organização e Arquivamento no Google Drive e GitHub (B.5)

O trabalho de reorganização iniciado pelo Nicholas em `plano-reorganizacao-drive-axioma.docx` (17/10/2026) será continuado de forma incremental (sem refazer do zero), evoluindo para uma árvore fixa que conversa diretamente com a plataforma:

```text
Drive Projeto Axioma/
├── 00_Institucional/             # Relatórios anuais, ofícios, regulamentos oficiais
├── 01_Identidade_Visual/         # Logos (SVG/PNG), paleta, apresentações-base, cartazes
├── 02_Divulgacao_e_Captacao/     # Materiais institucionais de captação de escolas e ONGs
├── 03_Equipe_e_Horas/            # Horas de extensão por período, atas, formulários da equipe
├── 04_Turmas/
│   ├── 2025.2_Piloto/
│   ├── 2026.1/
│   ├── 2026.2/
│   └── 2027.1/                   # Padrão único para todas as próximas edições:
│       ├── 01_Administrativo/    # Restrito à coordenação: termos, catraca, documentos do IMPA Tech
│       ├── 02_Minicursos/        # Planilha-espelho de presença e notas, cronograma
│       ├── 03_Cursos_Longos/     # Planilha-espelho de presença e notas, cronograma
│       └── 04_Eventos_e_Fotos/   # Aula Magna, Cerimônia de Encerramento, fotos para o site
└── 99_Arquivo_e_Revisar/         # Planejamento 2025 + itens pendentes de decisão com Theo
```

- **Google Drive.** Arquivar automaticamente os documentos e as exportações gerados pelo site em destinos definidos por edição, turma e tipo de arquivo. Aplicar a política de acesso do tipo de dado antes da gravação. Termos e exportações administrativas usam destinos restritos. Reexecuções atualizam o arquivo quando aplicável ou preservam a revisão prevista. A limpeza do acervo existente segue o guia do Drive.
- **GitHub.** Organizar e versionar automaticamente código, documentação e materiais pedagógicos autorizados nos respectivos repositórios. A publicação usa uma lista de categorias e caminhos permitidos por repositório, com verificação de conteúdo sensível antes do envio. Termos, contatos de captação, dados de alunos, listas de presença, notas e exportações administrativas ficam no acervo institucional apropriado. Arquivos sem classificação seguem para revisão.

> **Guia dedicado para execução:** Todas as movimentações pendentes (Parte B original + duplicatas novas pós-17/10/2026) e o checklist de permissões/segurança estão detalhados no documento independente **`docs/orientacoes-drive-nicholas.md`** (e **`docs/orientacoes-drive-nicholas.pdf`**) para repasse direto ao Nicholas.

---

## 8. Hospedagem, Testes Gratuitos e Migração para o IMPA Tech (C.1 + D.5)

A proposta prevê execução local, ambiente de testes e produção institucional. Matheus é a referência para infraestrutura. O ambiente de testes, as contas e a configuração de publicação serão definidos à medida que a implementação avançar.

| Ambiente | Frontend (Next.js) | API (FastAPI) | Banco (PostgreSQL) | Custo |
| :--- | :--- | :--- | :--- | :--- |
| **1. Local (seu notebook)** | `docker compose up` (ou `npm run dev`) | `docker compose up` (`uv run`) | Container PostgreSQL local | R$ 0 |
| **2. Staging / Testes na Nuvem** | A definir com Matheus | A definir com Matheus | A definir com Matheus | A confirmar |
| **3. Produção (IMPA Tech)** | Container Docker (`docker-compose.yml`) | Container Docker (`docker-compose.yml`) | PostgreSQL local/gerenciado no servidor + backup diário | Domínio/infra IMPA Tech |

---

## 9. Roadmap em Fases e Matriz para Validação com o Theo

### Fases de Entrega

As fases organizam o trabalho. As entregas avançam conforme a disponibilidade da equipe, com datas e responsáveis por etapa em aberto. As regras detalhadas de frequência, notas, sincronização com Sheets, publicação de materiais e demais pontos do roteiro ficam para etapas posteriores.

- **Fase 0 — Fundação, Drive e Preview:** Reorganização do Drive seguindo o guia dedicado, ambiente local com `docker-compose.yml`, CI (lint, checagem de tipos e testes) e ambiente de prévia a definir.
- **Fase 1 — Identidade Visual, Homepage & Catálogo `aulas`:** aplicamos todas as melhorias A.1–A.4 (header bege `#efebe3`, SVGs oficiais, tipografia, atualização de conteúdo, acessibilidade e lint), adicionamos a galeria de fotos e conectamos o catálogo público de ementas de `Projeto-Axioma/aulas`.
- **Fase 2 — MVP Operacional 2027.1:** subimos PostgreSQL + FastAPI + cinco perfis, inscrição de alunos, prova objetiva, correção, aprovação e matrícula no site com ativação da conta de aluno + **Presença Híbrida (1-toque + QR + alerta 2 faltas)** + **Notas (Minicursos & Cursos Longos + sync bidirecional com Google Sheets)**.
- **Fase 3 — Gestão da Equipe, Horas & Ecossistema MCP:** entregamos a aba de Tarefas/Prazos integrada ao registro de Horas de Extensão, exportações padronizadas para a catraca e preparação da lista de elegíveis para o IMPA Tech e o servidor **`axioma-mcp`** para ADM, professores e supervisores, conforme as permissões de cada perfil.
- **Fase 4 — Expansão 2027+:** feedback semanal, cadastro de captação, acompanhamento de egressos, eventos e dados para o relatório institucional entram no escopo. A ordem de entrega será definida pela coordenação.

### Matriz de Decisão para Revisão com o Theo

| Processo Hoje no Drive | Recomendação | Fase Prevista |
| :--- | :--- | :--- |
| Chamada e presença (Minicursos + Cursos Longos) + alerta 2 faltas | **Automatizar (prioridade máxima)** | Fase 2 (MVP) |
| Notas (testes por questão + listas) + portal do aluno + sync Sheets | **Automatizar (prioridade máxima)** | Fase 2 (MVP) |
| Catálogo de ementas e materiais (`Projeto-Axioma/aulas`) | **Automatizar (leitura direta do GitHub)** | Fase 1 / Fase 2 |
| Tarefas/prazos da equipe + Horas de Extensão | **Automatizar (integrado no painel da equipe)** | Fase 3 |
| Certificados e comprovantes | **Preparar automaticamente os dados e a lista de elegíveis para o IMPA Tech.** A emissão e a validação ficam com o IMPA Tech. | Fase 3 |
| Automação com agentes de IA (`axioma-mcp`) | **Automatizar (via API + tokens pessoais)** | Fase 3 |
| Processo seletivo de alunos | **Implementar inscrição, aplicação da prova objetiva, correção, aprovação e matrícula no site.** | Fase 2 (MVP) |
| Termos de autorização e lista de catraca | **Tratar termos como sigilosos** e habilitar geração e envio após validar os controles de acesso. Preparar a lista de catraca em fluxo administrativo próprio. | Aprovação por membros da organização burocrática autorizados. Catraca em etapa posterior. |
| Recuperação de certificados e comprovantes por ex-alunos | **Disponibilizar documentos já emitidos pelo IMPA Tech**, com verificação de identidade. | A definir |
| Feedback semanal por disciplina | **Implementar**. O QR é uma opção de acesso ao formulário. | Fase 4 |
| Cadastro de captação de escolas e ONGs | **Manter instituições e contatos atualizados**, com inclusão de novos contatos e histórico por edição. A comunicação externa fica com a Coordenação de Extensão. | Fase 4 |
| Acompanhamento de egressos | **Implementar o acompanhamento**. Definir os indicadores depois. | Fase 4 |
| Relatório institucional anual | **Consolidar e exportar os dados no dashboard**. A redação e a revisão do relatório são manuais. | Fase 4 |
| Eventos do projeto | **Criar e publicar eventos no site** e acompanhar inscrições ou confirmações. | Fase 4 |
| Cronogramas, grade, ementas e regulamento | Publicar calendário e grade por edição, ementas do acervo pedagógico e regulamento vigente. | Catálogo na Fase 1. Calendário e grade a definir. |
| Organização e arquivamento no Drive e GitHub | **Automatizar por categoria, edição e destino autorizado**. | Estrutura inicial na Fase 0. Rotinas a definir. |

---

## 10. Marco Final Pós-Implementação (Tutoriais Oficiais)

> **Requisito registrado (executar somente após toda a plataforma estar aplicada e validada):**  
> Ao concluir a implementação, serão produzidos e publicados na **raiz do repositório `Projeto-Axioma/plataforma`**, seguindo integralmente a identidade visual oficial do Projeto Axioma, dois documentos em PDF:
>
> 1. **`TUTORIAL_SITE.pdf`** — Manual ilustrado passo a passo de uso da plataforma para público, alunos aprovados, membros, supervisores e ADM.
> 2. **`TUTORIAL_AGENTES_MCP.pdf`** — Guia separado e prático para membros da equipe conectarem seus agentes de IA (Claude, Antigravity, Codex) à API e ao servidor `axioma-mcp`, incluindo geração de token, exemplos de comandos e regras de segurança.
