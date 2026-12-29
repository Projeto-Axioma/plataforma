# Tarefas de correção pendentes

Lista para um conjunto de agentes corrigir em paralelo. Cada tarefa tem escopo fechado e a lista de arquivos que pode tocar. Os achados citados (AUT-01, EXM-01 etc.) estão em [auditoria.md](auditoria.md).

## Regras para quem executa

1. **Base:** a branch `seguranca/auditoria`. Uma branch por tarefa (`seguranca/t-03-prova`, por exemplo).
2. **Só toque nos arquivos listados na tarefa.** Se precisar de outro, pare e avise: provavelmente há conflito com outra tarefa.
3. **Nada que funciona pode parar de funcionar.** Antes e depois:
   - `cd api && uv run ruff check . && uv run pytest -q` (95 testes hoje);
   - `cd mcp && uv run ruff check . && uv run pytest -q` (16 testes hoje);
   - `npm run lint && npx tsc --noEmit && npm run build` para o que tocar o site.
4. **Toda correção vem com teste** que falha sem ela e passa com ela.
5. **Migrations:** cada tarefa que precise de uma usa o número indicado nela, para duas tarefas não criarem a mesma revisão. Se as tarefas forem integradas fora de ordem, ajuste o `down_revision` na integração.
6. **Não faça:** push, pull request, mudança de configuração no GitHub, na Vercel ou no Render, troca de segredo, teste contra produção, edição manual de `package-lock.json` ou `uv.lock`.
7. **Next.js 16:** leia o guia em `node_modules/next/dist/docs/` antes de usar uma API do Next.
8. **Texto para o usuário em português do Brasil.**

## Conflitos de arquivo

As tarefas têm conjuntos de arquivos disjuntos, com estas exceções, que devem rodar em sequência:

| Sequência | Arquivo em comum |
|---|---|
| T-06, depois T-07 | `api/app/api/v1/academic.py`, `api/app/schemas/academic.py` |
| T-12, depois T-21 | `api/app/api/v1/auth.py` |
| T-12, depois o item 2 de T-16 | `api/app/api/v1/auth.py`, `api/app/schemas/auth.py` |
| T-01, depois T-14 | `next.config.ts` só é tocado por T-14, mas a CSP precisa ser conferida já no Next atualizado |
| T-01, depois T-20 | `package.json` (T-20 só o toca se precisar de um script novo) |

Arquivos tocados por mais de uma tarefa em blocos diferentes (o merge é trivial, mas integre uma de cada vez):

- `lib/api.ts`: T-03 (tipos de seleção), T-06 (acadêmico), T-08 (edições) e T-16 (chaves);
- `api/app/core/config.py`: T-13 (padrões e validação) e T-21 (variáveis de e-mail).

## Resumo

| ID | Título | Achados | Severidade mais alta | Esforço | Modelo sugerido |
|---|---|---|---|---|---|
| T-01 | Atualizar o Next.js | DEP-01, DEP-03 | alta | M | Sonnet |
| T-02 | Atualizar Starlette e travas Python | DEP-02 | baixa | P | Haiku |
| T-03 | Prova e seleção (API) | EXM-01 a EXM-04, AUZ-02, EXM-06 | alta | G | **modelo mais forte** |
| T-04 | Matrícula e documentos | AUZ-01, AUZ-08, UPL-01, UPL-02, EXM-06 | média | M | Sonnet |
| T-05 | Exclusão dos documentos no fim do prazo de guarda | UPL-03 | média | M | Sonnet, com decisão humana |
| T-06 | Acadêmico e Sheets | AUZ-03, AUZ-04, AUZ-05, INJ-03, INJ-04 | média | M | Sonnet |
| T-07 | Presença por QR | EXM-05, WEB-08 | média | M | **modelo mais forte** |
| T-08 | Edições e health públicos | AUZ-04, INF-03 | média | P | Haiku |
| T-09 | Tarefas e horas | KEY-06, AUZ-06, AUZ-07, INJ-02, INJ-03, INF-07 | baixa | M | Sonnet |
| T-10 | Analytics e pseudônimos | KEY-05 | baixa | M | Sonnet |
| T-11 | Equipe: auditoria, cache e formulário | PRV-02, PRV-03, AUZ-09 | baixa | M | Sonnet |
| T-12 | Autenticação: OAuth, registro e logout | AUT-03, AUT-04, AUT-06, AUT-02 | média | M | **modelo mais forte** |
| T-13 | Administração e configuração | AUT-08, AUT-09, INF-01 | alta (condicional) | M | Sonnet |
| T-14 | Site: CSP, proxy, imagens e robots | WEB-01, WEB-02, WEB-04, WEB-09 | média | M | Sonnet |
| T-15 | Site: URLs seguras e chaves de objeto | WEB-05, WEB-06 | baixa | P | Haiku |
| T-16 | Chaves: painel, expiração e região | KEY-02, KEY-07 | média | M | Sonnet |
| T-17 | Servidor MCP | KEY-03, KEY-08 | média | M | Sonnet |
| T-18 | Workflows do GitHub | CI-02, DEP-03 | média | P | Sonnet |
| T-19 | Imagens Docker | INF-06 | baixa | P | Haiku |
| T-20 | Sincronização de fotos do Drive | PRV-01 | média (condicional) | M | Sonnet |
| T-21 | E-mail transacional e verificação de e-mail | AUT-07, AUT-04, EXM-01, PRV-04 | alta | G | **modelo mais forte**, com decisão humana |
| T-22 | Tela da prova: cronômetro | WEB-07 | baixa | P | Haiku |

Tarefas que só uma pessoa com acesso aos painéis pode fazer estão no fim (H-01 a H-08). Várias delas valem mais que as tarefas de código: comece por H-01 e H-02.

---

## Tarefas para agentes

### T-01 · Atualizar o Next.js
- **Achados:** DEP-01, DEP-03.
- **Escopo:** subir `next` e `eslint-config-next` para a versão de segurança mais recente da linha 16 (em 19/12/2026 a pesquisa apontava 16.5.2; confirme com `npm view next version` e com o blog de segurança do Next). Use `npm install next@<versão> eslint-config-next@<versão>`, nunca edição manual do lock. Rode `npm audit` de novo e anote o que sobrar.
- **Arquivos:** `package.json`, `package-lock.json`. Outros arquivos só se a atualização exigir (liste-os no relatório).
- **Verificação:** lint, tsc e build; abrir `/`, `/equipe`, `/entrar` e um painel autenticado em `next start` contra a API local; conferir que os cabeçalhos de `next.config.ts` continuam presentes.
- **Cuidado:** leia as notas de versão entre 16.2 e a versão escolhida em `node_modules/next/dist/docs/` depois de instalar.

### T-02 · Atualizar Starlette e travas Python
- **Achados:** DEP-02.
- **Escopo:** `uv lock --upgrade-package starlette` em `api/` e em `mcp/`. Acrescentar um teste que mostre que `GET /api/v1/admin/users%0A` responde 404 depois da atualização (hoje casa com a rota). Rodar `uvx pip-audit` sobre a exportação dos dois locks.
- **Arquivos:** `api/uv.lock`, `mcp/uv.lock`, `api/tests/test_dependencias.py` (novo).
- **Se a versão nova ainda casar `%0A`:** não force; registre no relatório e deixe o teste marcado como esperado-falho, com a explicação.

### T-03 · Prova e seleção (API)
- **Achados:** EXM-01, EXM-02, EXM-03, EXM-04, AUZ-02, EXM-06.
- **Escopo:**
  1. Não devolver `score`, `exam_score` nem `ranking_position` ao candidato enquanto o resultado não for publicado. Criar o campo `results_published` na edição (padrão falso) e uma rota de ADM para publicar.
  2. Tirar `admin_notes` da resposta do candidato; manter só na resposta administrativa.
  3. Janela absoluta da prova: `exam_starts_at` e `exam_ends_at` na edição; iniciar e salvar respostas só dentro dela; desligar `exam_open` encerra tentativas em curso.
  4. Padrões seguros: `exam_open=False` no seed e `is_published=False` no esquema de criação de questão.
  5. Conferir a situação da inscrição ao iniciar a prova (desistente não inicia).
  6. Ranking: excluir "não selecionado"; antes de ranquear, corrigir tentativas em andamento já expiradas; recusar o ranking com a prova aberta.
  7. Reingresso: gravar `returning_verified=False` quando não houver matrícula em edição anterior e destacar na resposta administrativa.
  8. `with_for_update()` na tentativa ao salvar e ao enviar; `IntegrityError` vira 409.
  9. Limite de taxa em `POST /selection/applications` e em `POST /exams/attempts/start`, com `app.core.rate_limit`.
- **Arquivos:** `api/app/api/v1/exams.py`, `api/app/api/v1/selection.py`, `api/app/schemas/selection.py`, `api/app/services/selection_helpers.py`, `api/app/services/ranking.py`, `api/app/services/exam_grading.py`, `api/app/services/seed.py`, `api/app/models/edition.py`, `api/app/models/selection.py`, `api/alembic/versions/0009_exam_window_and_results.py` (novo), `api/tests/test_selection_and_enrollment.py`, `api/tests/test_exam_security.py` (novo), `components/selection/CandidateSelectionView.tsx`, `components/selection/AdminSelectionView.tsx` e os tipos de seleção em `lib/api.ts`.
- **Por que modelo mais forte:** muda regras do processo seletivo e respostas usadas por três telas. As decisões marcadas em `docs/problemas-a-resolver.md` (o que o candidato vê do resultado, regra de corte) são da coordenação: implemente o padrão conservador (não mostrar) e deixe configurável.
- **Não inclui:** embaralhar questões por tentativa e verificação de e-mail (T-21).

### T-04 · Matrícula e documentos
- **Achados:** AUZ-01, AUZ-08, UPL-01 (complemento), UPL-02 (complemento), EXM-06.
- **Escopo:**
  1. Registrar na auditoria o download de documento e a listagem de matrículas (`enrollment.document_downloaded`, só com identificadores).
  2. Resposta reduzida para MEMBRO na listagem (nome, turma, situação dos documentos); dados do responsável e data de nascimento só para ADM. Paginação com `limit` e `offset`.
  3. Bloquear reenvio quando a inscrição está matriculada ou o documento está aprovado, salvo reabertura por revisor.
  4. Validar a estrutura do arquivo: regravar PNG e JPEG com Pillow (sem EXIF); recusar PDF que contenha `/JavaScript`, `/OpenAction`, `/Launch` ou `/EmbeddedFile`.
  5. `max_files=1` e `max_fields` baixos no formulário de envio; `IntegrityError` vira 409; apagar o arquivo gravado se a transação falhar.
- **Arquivos:** `api/app/api/v1/enrollments.py`, `api/app/services/storage.py`, `api/tests/test_enrollment_security.py` (novo), `components/enrollment/AdminEnrollmentReviewView.tsx` (só se a resposta reduzida exigir).
- **Cuidado:** os testes atuais usam arquivos mínimos como `b"%PDF-1.4 ..."`; a validação nova não pode recusar PDFs válidos e simples.

### T-05 · Exclusão dos documentos no fim do prazo de guarda
- **Achados:** UPL-03.
- **Já feito:** os arquivos entram no banco e seguem para um drive compartilhado (`api/app/services/enrollment_files.py`, migration `0015_documentos_no_drive`).
- **Escopo:** rotina que apaga os documentos quando acabam os 5 anos de guarda da página de privacidade, no banco e no drive compartilhado, com registro na auditoria.
- **Depende de:** drive compartilhado criado e vinculado (H-02). Com o papel de Colaborador, a conta do site não apaga arquivos lá: decidir se ela sobe para Administrador de conteúdo ou se a coordenação apaga à mão.
- **Arquivos:** `api/app/services/enrollment_files.py`, `api/app/services/google_drive.py`, `api/tests/test_documentos_drive.py`.

### T-06 · Acadêmico e Sheets
- **Achados:** AUZ-03, AUZ-04 (parte do aluno), AUZ-05, INJ-03, INJ-04.
- **Escopo:**
  1. Validar `sheets_spreadsheet_id` com `^[A-Za-z0-9_-]{20,100}$` (turma e planilha de horas).
  2. Só ADM altera `sheets_spreadsheet_id` e `sheets_tab_name` da turma; auditoria com o valor antigo e o novo.
  3. Resposta de turma para aluno sem `github_path`, `sheets_*` e `last_synced_at`.
  4. Avisos da prévia de importação sem conteúdo de células (só linha e coluna).
  5. Auditoria por aluno em notas e frequência (`student_user_id`, `assessment_id`, valor antigo e novo); auditar `export.csv`.
  6. `max_length` nas listas e em `csv_content` (cerca de 1 MB); limite de chaves em `question_scores_json`; recusar duplicatas com 400; rejeitar `nan` com `math.isfinite`.
  7. Filtrar `slug` e `code` para `[A-Za-z0-9._-]` nos nomes de arquivo de download.
- **Arquivos:** `api/app/api/v1/academic.py`, `api/app/api/v1/sheets.py`, `api/app/services/sheets_sync.py`, `api/app/schemas/academic.py`, `api/tests/test_academic_security.py` (novo), `components/academic/SheetsSyncPanel.tsx` (se o campo virar somente leitura para MEMBRO) e os tipos acadêmicos em `lib/api.ts`.
- **Não toque** em `api/app/schemas/operations.py` (é de T-09): a validação do identificador da planilha de horas fica lá.

### T-07 · Presença por QR
- **Situação:** feita com um desenho mais forte que o do escopo abaixo. O código vale segundos, não há mais código digitado e quem marca é o celular cadastrado do aluno. Ver [chamada pelo celular](../chamada-pelo-celular.md).
- **Achados:** EXM-05, WEB-08.
- **Depende de:** T-06 (mesmos arquivos da API).
- **Escopo:** validade máxima do código de cerca de 5 minutos; renovar o código na tela da equipe a cada 30 a 60 segundos; o check-in por QR não sobrescreve registro lançado à mão; limite de tentativas por aluno; token no fragmento da URL (`#token=`) com limpeza por `history.replaceState`.
- **Arquivos:** `api/app/api/v1/academic.py` (só as rotas de QR), `api/app/schemas/academic.py` (só `QRSessionOpenRequest`), `api/app/services/attendance.py`, `api/tests/test_attendance_qr.py` (novo), `components/academic/AttendanceStaffWorkspace.tsx`, `components/academic/StudentAttendanceWorkspace.tsx`.
- **Por que modelo mais forte:** muda o fluxo usado em sala todo sábado; um erro impede a chamada. Prever o que acontece se a rede cair no meio da renovação.

### T-08 · Edições e health públicos
- **Achados:** AUZ-04 (parte do visitante), INF-03.
- **Escopo:** criar um esquema público de edição sem `hours_sheets_spreadsheet_id`, `hours_sheets_tab_name` e `hours_last_synced_at`; `/health` sem o campo `env` (ou só para requisições internas). Conferir que nenhuma tela lê esses campos a partir de `/editions` (`GET /extension-hours/sheets` já os entrega à equipe).
- **Arquivos:** `api/app/api/v1/editions.py`, `api/app/schemas/admin.py`, `api/app/api/v1/health.py`, `api/tests/test_health.py`, `api/tests/test_public_endpoints.py` (novo), `lib/edition.ts` e o tipo de edição em `lib/api.ts`.
- **Cuidado:** `docs/deploy-nuvem.md` manda conferir `"env":"production"` em `/health`. Esse arquivo é de T-13: se tirar o campo, diga no relatório para o texto ser atualizado lá.

### T-09 · Tarefas e horas
- **Achados:** KEY-06, AUZ-06, AUZ-07, INJ-02, INJ-03, INF-07.
- **Escopo:**
  1. MEMBRO vê só as próprias horas na lista e no resumo (mesmo filtro do CSV); sem `email` nas respostas quando o canal é `mcp`.
  2. Auditoria da edição de tarefa com o valor anterior, truncado.
  3. Data das horas dentro da edição e não futura. **Pergunte à coordenação antes.** O limite de 12 horas por pessoa por dia já existe.
  4. `csv.QUOTE_ALL` nas exportações.
  5. Validar o identificador da planilha de horas (mesma expressão de T-06).
  6. Espelhamento no Sheets fora da requisição, com uma trava por edição e reaproveitamento do token.
  7. Paginação nas listagens.
- **Arquivos:** `api/app/api/v1/operations.py`, `api/app/schemas/operations.py`, `api/app/services/extension_hours_sheets.py`, `api/tests/test_operations_security.py` (novo), `api/tests/test_tasks_and_extension_hours.py` e `api/tests/test_extension_hours_sheets.py` (só para ajustar expectativas).
- **Nota:** os testes de `mcp/` usam respostas simuladas e não dependem do formato real destas rotas; não é preciso tocá-los.

### T-10 · Analytics e pseudônimos
- **Achados:** KEY-05.
- **Escopo:** suprimir média, mediana, desvio, faixas e recortes demográficos quando o grupo tiver menos de 5 alunos; calcular `ALUNO-XXXXXXXX` com HMAC-SHA-256 e um segredo do servidor (derivado de `JWT_SECRET_KEY` com um rótulo fixo, para não criar variável obrigatória); no canal `mcp`, trocar `member_name` e `member_user_id` por pseudônimo.
- **Arquivos:** `api/app/api/v1/analytics.py`, `api/app/api/v1/mcp_read.py`, `api/app/schemas/analytics.py`, `api/app/schemas/mcp_read.py`, `api/tests/test_analytics_privacy.py` (novo).
- **Cuidado:** os testes atuais de analytics e de MCP usam turmas pequenas; ajuste as expectativas sem remover asserções de segurança.

### T-11 · Equipe: auditoria, cache e formulário
- **Achados:** PRV-02, PRV-03, AUZ-09.
- **Escopo:** a auditoria de perfis grava só os nomes dos campos alterados; ao excluir um perfil, limpar `metadata_json` dos registros `equipe.*` daquele perfil; foto pública com `Cache-Control: public, max-age=86400` e revalidação por ETag; consentimento aceito só com o texto exato da opção afirmativa; teto de respostas processadas por importação.
- **Arquivos:** `api/app/api/v1/team.py`, `api/app/services/team_form_import.py`, `api/app/services/team_profiles.py`, `api/tests/test_team_profiles.py`.

### T-12 · Autenticação: OAuth, registro e logout
- **Achados:** AUT-03, AUT-04, AUT-06, AUT-02 (complemento).
- **Escopo:**
  1. `state` do OAuth vinculado ao navegador: cookie `HttpOnly`, `Secure`, `SameSite=Lax` com valor aleatório gravado em `/google/start`; o hash dele dentro do `state`; conferência no callback.
  2. Ticket de troca de uso único (guardar o `jti` usado até expirar; tabela pequena ou memória com limpeza) e conferência da declaração `hd` do Google.
  3. Limite de taxa no registro; resposta do registro que não confirme a existência do e-mail quando T-21 existir (até lá, manter o 409 e registrar o risco).
  4. "Sair de todos os aparelhos": rota que incrementa `session_version`. Não mudar o logout simples sem decisão da coordenação.
- **Arquivos:** `api/app/api/v1/auth.py`, `api/app/core/security.py`, `api/app/schemas/auth.py`, `api/tests/test_auth_and_rbac.py`, `api/tests/test_auth_security.py` (novo), `api/alembic/versions/0011_oauth_ticket_use.py` (novo, só se optar por tabela).
- **Por que modelo mais forte:** fluxo de login; um erro tranca toda a equipe para fora. Testar o fluxo completo com o Google simulado, como os testes atuais fazem.
- **Não toque** em `api/app/api/deps.py` nem em `api/app/core/rate_limit.py` (use o que existe).

### T-13 · Administração e configuração
- **Achados:** AUT-08, AUT-09, INF-01 (complemento).
- **Escopo:** exigir `OWNER_EMAILS` não vazio fora de development; perfis ADM, SUPERVISOR e MEMBRO só para contas com provedor Google; impedir o rebaixamento ou a desativação do último ADM ativo (contagem com `FOR UPDATE`); ao rebaixar ou desativar alguém, revogar as chaves e incrementar `session_version`; trocar o padrão de `app_env` para `production` (o `docker-compose.yml` e o `api/tests/conftest.py` já definem `development` de forma explícita); corrigir em `docs/deploy-nuvem.md` a frase que diz `SameSite=None`.
- **Arquivos:** `api/app/api/v1/admin.py`, `api/app/core/config.py`, `api/tests/test_admin_security.py` (novo), `docs/deploy-nuvem.md`. Outros testes só se construírem `Settings()` sem `app_env` (liste-os no relatório).
- **Cuidado:** mudar o padrão de `app_env` quebra qualquer uso local que não defina a variável. Procure todos os lugares que constroem `Settings()` sem `app_env` (testes inclusive) antes de mudar.

### T-14 · Site: CSP, proxy, imagens e robots
- **Achados:** WEB-01, WEB-02, WEB-04, WEB-09.
- **Depende de:** T-01, para a conferência valer na versão nova do Next.
- **Escopo:**
  1. Abrir todos os painéis logado (com os cinco perfis do login de desenvolvimento) em `next start` e conferir no console se há violação da política em modo de relatório. Sem violação, promover `Content-Security-Policy-Report-Only` para `Content-Security-Policy`.
  2. Restringir o proxy a `/api/backend/api/v1/:path*`, depois de confirmar com `grep` que nenhuma chamada usa outro caminho (o redirecionamento do OAuth usa `/api/v1/`).
  3. `images.localPatterns` só para `/images/**` e `/brand/**`, depois de conferir como as fotos da equipe são carregadas (se passarem por `next/image` com `/api/backend/...`, inclua esse caminho).
  4. `app/painel/layout.tsx` com `robots: { index: false, follow: false }` e `app/robots.ts` desautorizando `/painel` e `/api`.
- **Arquivos:** `next.config.ts`, `app/robots.ts` (novo), `app/painel/layout.tsx` (novo ou existente).
- **Cuidado:** o download de CSV por `blob:` (`components/DashboardWorkspace.tsx`) e o QR em `data:` precisam continuar funcionando. Testar também no Safari, se possível.

### T-15 · Site: URLs seguras e chaves de objeto
- **Achados:** WEB-05, WEB-06.
- **Escopo:** criar `lib/safe-url.ts` com `safeHttpUrl()` (aceita só `http:` e `https:`; devolve `undefined` para o resto) e aplicar nos cinco `href` listados no achado e em `lib/team.ts`; trocar a indexação direta por `Object.hasOwn` nos dois componentes do achado WEB-06.
- **Arquivos:** `lib/safe-url.ts` (novo), `lib/team.ts`, `components/TeamDirectory.tsx`, `components/academic/MaterialsWorkspace.tsx`, `components/academic/GradesStudentView.tsx`, `components/operations/TeamTasksAndHoursView.tsx`, `components/operations/ExtensionHoursSheetsPanel.tsx`, `components/AuthLoginPanel.tsx`, `components/PortalModuleView.tsx`.

### T-16 · Chaves: painel, expiração e região
- **Achados:** KEY-02, KEY-07.
- **Escopo:**
  1. Remover "Sem expiração" do painel e recusar `expires_in_days: null` na API (ou restringir a ADM, conforme a coordenação decidir). Chaves existentes sem prazo continuam válidas; listar quantas são no relatório.
  2. Trecho de configuração com a URL pública da API: a API passa a devolver `public_api_url` em `/api/v1/auth/config` (variável `PUBLIC_API_URL`, opcional) e o painel a usa.
  3. Limpar a chave revelada da memória depois de 5 minutos e ao sair da página.
  4. Opcional: enriquecer as origens com país e provedor, se a coordenação aprovar uma base GeoIP; sem base, manter a rede.
  5. Só depois de o GitHub aceitar o pedido do programa de parceiros (H-07): rota que confere a assinatura do GitHub e repassa cada `token` à lógica de `report-leak`.
- **Arquivos:** `components/ApiKeysPanel.tsx`, `api/app/schemas/api_key.py`, `api/app/api/v1/api_keys.py`, `api/app/services/api_key_guard.py`, `api/tests/test_api_keys_and_mcp.py`, `api/tests/test_security_hardening.py`, os tipos de chave em `lib/api.ts`. Para o item 2, também `api/app/schemas/auth.py` e a rota `/auth/config` em `api/app/api/v1/auth.py`: **combine com T-12**, que é dona desse arquivo, ou deixe o item 2 para depois dela.

### T-17 · Servidor MCP
- **Achados:** KEY-03, KEY-08.
- **Escopo:**
  1. Recusar `http://` para host que não seja local, com a variável `AXIOMA_ALLOW_INSECURE_HTTP=1` como escape (ajuste o teste existente, que usa `http://api.local:5001`, para usar a variável ou `https://`).
  2. Modo só leitura: com `AXIOMA_MCP_READ_ONLY=1`, não registrar `criar_ou_atualizar_tarefa` nem `registrar_horas_extensao`.
  3. Saída das ferramentas: truncar campos de texto livre (por exemplo, 500 caracteres), remover caracteres de controle e embrulhar cada um em um objeto `{"texto_nao_confiavel": "..."}`, ou omitir `description` e `notes` por padrão, com um parâmetro para pedir o texto completo.
  4. Validar `edition_id` e os demais identificadores passados como parâmetro de consulta.
  5. Atualizar `mcp/README.md` com os cuidados de [chaves-mcp.md](chaves-mcp.md).
- **Arquivos:** `mcp/axioma_mcp/server.py`, `mcp/axioma_mcp/client.py`, `mcp/tests/test_mcp_server.py`, `mcp/tests/test_mcp_security.py`, `mcp/README.md`.
- **Cuidado:** mudar o formato da saída muda o que os agentes da equipe recebem; descreva a mudança no README.

### T-18 · Workflows do GitHub
- **Achados:** CI-02, DEP-03.
- **Escopo:** fixar cada action pelo SHA completo do commit, com a versão em comentário (obtenha o SHA com `gh api repos/<dono>/<action>/git/ref/tags/<tag>`); instalar a CLI da Vercel em versão exata; passar `VERCEL_TOKEN` só no `env` dos passos que o usam; rodar os passos do Drive só em `push` para a `main`; `id-token: write` só onde é preciso; criar `.github/dependabot.yml` (npm, uv e github-actions, semanal); novo job com `npm audit --omit=dev --audit-level=high` e `uvx pip-audit`.
- **Arquivos:** `.github/workflows/ci.yml`, `.github/workflows/vercel-deploy.yml`, `.github/workflows/render-deploy.yml`, `.github/dependabot.yml` (novo).
- **Cuidado:** não dá para executar os workflows localmente. Confira a sintaxe com atenção e peça a quem integrar para acompanhar a primeira execução. O job de auditoria vai falhar enquanto T-01 não entrar: deixe-o como não obrigatório até lá.

### T-19 · Imagens Docker
- **Achados:** INF-06.
- **Escopo:** fixar por digest as imagens `node:22-alpine`, `python:3.12-slim` e `ghcr.io/astral-sh/uv` (com a versão em comentário); acrescentar `api`, `mcp`, `scripts`, `docker-compose.yml` e `render.yaml` ao `.dockerignore` da raiz.
- **Arquivos:** `Dockerfile`, `api/Dockerfile`, `.dockerignore`.
- **Cuidado:** o Render constrói a API a partir de `api/Dockerfile`. Sem Docker na máquina, não há como testar o build: diga isso no relatório.

### T-20 · Sincronização de fotos do Drive
- **Achados:** PRV-01 (parte do script).
- **Escopo:** regravar cada imagem sem metadados antes de salvar; abortar o download ao passar de 5 MB (hoje o limite é conferido depois de carregar tudo); aceitar `DRIVE_API_BASE` só para `localhost`; opção para gerar um pull request com as fotos novas em vez de publicar direto (ou `--dry-run` com aprovação).
- **Arquivos:** `scripts/sync-drive-photos.ts`, `package.json` (só se precisar de script novo).
- **Depende de decisão humana:** H-06.

### T-21 · E-mail transacional e verificação de e-mail
- **Achados:** AUT-07, AUT-04, EXM-01, PRV-04.
- **Depende de:** T-12 (mesmo arquivo) e de decisão humana: qual serviço de e-mail e qual remetente institucional.
- **Escopo:** envio automático do link de senha que hoje um ADM manda pelo painel (o link sai de `issue_code`, em `api/app/services/password_reset.py`); verificação de e-mail no registro (a conta só se inscreve e só inicia a prova depois de confirmar); registro que responde sempre "se o e-mail for válido, enviamos uma mensagem"; confirmação do responsável por e-mail para menores.
- **Arquivos:** `api/app/api/v1/auth.py`, `api/app/services/email.py` (novo), `api/app/core/config.py` (só as variáveis de e-mail), `api/app/models/user.py`, `api/alembic/versions/0012_email_verification.py` (novo), `api/tests/test_email_flows.py` (novo), `components/RegisterForm.tsx`, `components/PasswordResetRequestForm.tsx`, `render.yaml`.
- **Cuidado:** o plano grátis do Render [bloqueia as portas de SMTP](https://render.com/docs/outbound-connections) (25, 465 e 587). O serviço escolhido precisa aceitar envio por API HTTP.
- **Por que modelo mais forte:** fluxo de conta de menores, com dependência externa e impacto direto na inscrição.

### T-22 · Tela da prova: cronômetro
- **Achados:** WEB-07.
- **Escopo:** calcular o tempo restante a partir de `remaining_seconds` devolvido pela API e de `performance.now()`, em vez de `Date.now()` contra `expires_at`; trocar o texto fixo "3 horas" pela duração da edição.
- **Arquivos:** `components/selection/OnlineExamRunner.tsx`.
- **Não toque** nos outros componentes de `components/selection/` (são de T-03).

---

## Tarefas para pessoas (exigem acesso aos painéis)

Nenhuma delas pode ser feita por agente: mexem em configuração de produção ou dependem de decisão.

### H-01 · GitHub: ligar as proteções do repositório (CI-01)
1. **Settings > Advanced Security:** ligar secret scanning, push protection, alertas do Dependabot e atualizações de segurança. São gratuitos em repositório público.
2. **Settings > Branches (ou Rules):** proteger a `main`: pull request obrigatório, uma aprovação, verificações `CI` obrigatórias, sem push forçado e sem exclusão.
3. **Settings > Actions > General:** permitir só actions do GitHub e as verificadas, e exigir fixação por SHA (depois de T-18).
4. **Settings > Secrets and variables > Actions > Variables:** criar `AXIOMA_API_URL` com a URL pública da API, para o CI revogar chaves `axm_` vazadas.
5. Exigir verificação em duas etapas de todos os membros da organização.

### H-02 · Render: conferir e ajustar o ambiente (INF-01, AUT-05, KEY-04, UPL-03, INF-05)
1. Conferir `APP_ENV=production`, `DEV_AUTH_BYPASS=false`, `COOKIE_SAMESITE=lax`, `COOKIE_SECURE=true`, `JWT_SECRET_KEY` longo e único, `OWNER_EMAILS` preenchido e `ALLOWED_ORIGINS` só com o domínio do site.
2. Descobrir o valor certo de `TRUSTED_PROXY_HOPS`: emitir uma chave de teste, chamar a API de um IP conhecido, abrir "Ver detalhes" da chave no painel e aumentar o valor (0, 1, 2) até o IP mostrado ser o do cliente. Nunca pôr um valor maior que o necessário.
3. Decidir se `API_KEY_ANOMALY_ACTION` fica em `alert` ou passa a `revoke`.
4. Apagar `GITHUB_READONLY_TOKEN` e revogar o token no GitHub.
5. Criar o drive compartilhado dos documentos de matrícula e vincular a pasta em Painel > Matrículas, antes da convocação ([passo a passo](../integracao-drive.md#documentos-de-matrícula)).
6. Depois do deploy desta branch: conferir que `/docs` responde 404 e que `GET /health` responde 200.

### H-03 · Vercel: previews e variáveis (INF-02)
1. Ver para onde `API_INTERNAL_URL` e `NEXT_PUBLIC_API_URL` apontam no ambiente Preview. Preview não deve falar com a API de produção.
2. Ligar a proteção de deploys (Deployment Protection) para previews.
3. Marcar como sensíveis as variáveis que forem segredo.
4. Conferir, em um preview desta branch, que os cabeçalhos de segurança aparecem e se o proxy repassa `X-Forwarded-For` à API.

### H-04 · Google: planilhas, conta de serviço e formulário (AUZ-03, AUZ-04, AUZ-09, INF-05)
1. Nenhuma planilha de notas ou de horas compartilhada como "qualquer pessoa com o link".
2. Listar o que está compartilhado com a conta de serviço e remover o que não for da plataforma.
3. Considerar contas de serviço separadas para Sheets e para Forms e Drive.
4. Condição do Workload Identity Provider: só o repositório `Projeto-Axioma/plataforma` e a branch `main`.
5. Formulário da equipe: exigir login e restringir ao domínio institucional.

### H-05 · Banco de produção: contas de teste (INF-04)
Rodar no console do Neon: `SELECT email, role, is_active FROM users WHERE email LIKE '%@dev.axioma.example';`. Se houver alguma, desativar (`is_active = false`) e investigar como foi criada.

### H-06 · Fotos com estudantes (PRV-01)
Conferir a autorização de imagem de cada uma das 9 fotos de `public/images/galeria/`. Definir quem aprova fotos novas e como atender a pedidos de retirada. Lembrar que o histórico do git de um repositório público guarda a foto mesmo depois de removida.

### H-07 · GitHub: programa de parceiros de secret scanning
Escrever para `secret-scanning@github.com` pedindo a inclusão do padrão `axm_[0-9A-Za-z]{42}`, conforme [chaves-mcp.md](chaves-mcp.md). Se o GitHub aceitar, abrir o item 5 de T-16.

### H-08 · Papéis de incidente e ensaio
Preencher a tabela "Quem faz o quê" de [resposta-a-incidente.md](resposta-a-incidente.md) e fazer o ensaio local do kill switch descrito lá. Definir o prazo de retenção de `audit_logs` e de `api_key_usage` (PRV-02).
