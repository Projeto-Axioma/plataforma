# Resposta a incidente · Plataforma do Projeto Axioma

O que fazer se a plataforma for invadida, se uma chave ou senha vazar ou se houver suspeita de acesso indevido a dados de alunos. A plataforma guarda dados pessoais de menores de idade: na dúvida, trate como incidente.

**Este documento não foi executado em produção.** O kill switch foi ensaiado só em uma instância local. Nenhum segredo foi trocado durante a auditoria. Os caminhos de menu dos painéis (Render, Vercel, Google, Neon, GitHub) estão descritos de forma geral e podem ter mudado: confira na hora.

## Em uma página

1. **Avise** a coordenação e combine quem conduz. Anote a hora de cada passo.
2. **Contenha** com o kill switch (5 minutos):
   ```bash
   # da raiz do repositório, com a URL do banco de produção em DATABASE_URL
   uv run --project api python scripts/kill_switch.py --status
   uv run --project api python scripts/kill_switch.py --tudo --modo read_only \
     --motivo "descreva em uma linha" --confirmar "EU CONFIRMO"
   ```
3. **Preserve as evidências** antes de limpar qualquer coisa (seção 4).
4. **Troque os segredos** na ordem da seção 5.
5. **Investigue** pela trilha de auditoria (seção 6).
6. **Comunique** (seção 7) e só então **volte ao normal** (seção 8).

## 1. Quando acionar

| Sinal | Gravidade | Primeira ação |
|---|---|---|
| Chave `axm_` em repositório, chat, captura de tela ou log | Alta | Revogar a chave (seção 2.1) |
| Alerta "rede nova" ou "tentativa de uso após a revogação" em uma chave que o dono não reconhece | Alta | Revogar a chave e as sessões da pessoa |
| Segredo de infraestrutura exposto (`JWT_SECRET_KEY`, `DATABASE_URL`, JSON da conta de serviço, `VERCEL_TOKEN`, deploy hook) | Crítica | Kill switch completo e troca do segredo |
| Conta de ADM comprometida ou perfil alterado sem explicação na auditoria | Crítica | Kill switch completo |
| Deploy em produção que ninguém da equipe fez | Crítica | Kill switch em `maintenance` e seção 5.5 |
| Dados de alunos fora da plataforma (planilha pública, arquivo em lugar indevido) | Crítica | Seções 4 e 7 |
| Site fora do ar ou lento sem causa conhecida | Média | Ver os logs do Render; o modo `read_only` reduz a carga |

## 2. Contenção

### 2.1 Uma chave vazou

Qualquer um destes caminhos revoga na hora (a API consulta o banco a cada requisição, sem cache):

- **Pelo site:** `/painel/chaves`, botão "Revogar". O ADM vê as chaves de todos em "Todas da equipe".
- **Só com a chave em mãos, sem login:**
  ```bash
  curl -X POST https://<api>/api/v1/api-keys/report-leak \
    -H 'Content-Type: application/json' -d '{"key":"axm_..."}'
  ```
- **Todas as chaves de uma pessoa, com as sessões dela:**
  ```bash
  uv run --project api python scripts/kill_switch.py --revogar-chaves \
    --invalidar-sessoes --usuario pessoa@impatech.edu.br --confirmar "EU CONFIRMO"
  ```

Depois: veja em "Ver detalhes" de onde a chave foi usada, e trate como incidente maior se houver origem que o dono não reconhece.

### 2.2 Kill switch completo

`scripts/kill_switch.py` fala direto com o banco. Não depende de a API estar no ar nem de uma sessão de ADM.

**Pré-requisitos:**

- o repositório clonado e o `uv` instalado;
- a URL do banco de produção. Ela está na variável `DATABASE_URL` do serviço `axioma-api` no Render (aba Environment) e no painel do Neon. Não a cole em chat nem a deixe no histórico do terminal:
  ```bash
  read -rs DATABASE_URL && export DATABASE_URL   # cole a URL e tecle Enter
  ```
- a migration `0008_security_hardening` aplicada (acontece sozinha no deploy desta branch). Se o script acusar erro de banco, use o plano B (2.4).

**O que cada opção faz:**

| Opção | Efeito | Quando vale |
|---|---|---|
| `--status` | Mostra modo, época das sessões e quantidade de chaves. Não altera nada | Na hora |
| `--revogar-chaves` | Revoga todas as chaves `axm_` ativas (ou as de `--usuario`) | Na requisição seguinte |
| `--invalidar-sessoes` | Encerra todas as sessões abertas (ou as de `--usuario`). Todos precisam entrar de novo | Na requisição seguinte |
| `--tudo` | As duas anteriores | |
| `--modo read_only` | A API recusa escrita (503). Leitura, login, logout e revogação de chaves continuam | Em até 5 segundos |
| `--modo maintenance` | A API recusa tudo (503), menos `/health` | Em até 5 segundos |
| `--modo off` | Volta ao normal | Em até 5 segundos |
| `--motivo "texto"` | Vai para a trilha de auditoria | |
| `--confirmar "EU CONFIRMO"` | Sem essa frase exata, o script só simula | |

**Propriedades:**

- **Simulação por padrão.** Sem a frase, o script lista o que faria e sai com código 2. Em um terminal interativo ele pergunta a frase.
- **Idempotente.** Rodar de novo não causa erro. A segunda execução revoga 0 chaves e mantém o modo. Cada execução de `--invalidar-sessoes` encerra também as sessões abertas desde a anterior.
- **Mostra o alvo.** A primeira linha traz o tipo, o host e o nome do banco, sem usuário nem senha. Confira antes de confirmar.
- **Deixa rastro.** Cada ação vira um registro em `audit_logs` com o canal `kill_switch`, o motivo e o usuário do sistema operacional de quem executou.

**Ensaio sem risco** (recomendado antes de precisar):

```bash
cd api && DATABASE_URL="sqlite+aiosqlite:////tmp/ensaio.db" uv run alembic upgrade head && cd ..
uv run --project api python scripts/kill_switch.py --status \
  --database-url "sqlite+aiosqlite:////tmp/ensaio.db"
uv run --project api python scripts/kill_switch.py --tudo --modo read_only \
  --confirmar "EU CONFIRMO" --database-url "sqlite+aiosqlite:////tmp/ensaio.db"
```

Os testes automáticos estão em `api/tests/test_kill_switch.py` (7 testes, inclusive a linha de comando de ponta a ponta).

### 2.3 Qual modo escolher

- **`read_only`**: para quando há suspeita de alteração indevida (notas, perfis, matrículas) mas a leitura pode continuar. Alunos ainda veem notas e materiais; ninguém altera nada. Em dia de prova ou de chamada, isso interrompe a prova e a chamada: avise a equipe.
- **`maintenance`**: para quando há suspeita de leitura indevida de dados de alunos, ou quando não se sabe o que o invasor alcança. O site público continua no ar (é estático), mas tudo que depende da API para.
- O modo também pode ser forçado pela variável `MAINTENANCE_MODE` no Render, que exige um novo deploy. Use-a se o banco estiver fora do ar ou comprometido.

### 2.4 Plano B, sem o script

Se o script não rodar (migration ausente, máquina sem `uv`):

1. **Chaves**, no console SQL do Neon:
   ```sql
   UPDATE api_keys SET is_revoked = true, revoked_at = now() WHERE is_revoked = false;
   ```
2. **Sessões:** troque `JWT_SECRET_KEY` no Render (seção 5.1). Todas as sessões caem quando o serviço reinicia.
3. **Parar a API:** no painel do Render, suspenda o serviço `axioma-api`.

## 3. Quem faz o quê

Preencha antes de precisar e mantenha atualizado (o documento `docs/problemas-a-resolver.md` registra que ainda falta definir quem atende incidentes).

| Papel | Quem | Tem acesso a |
|---|---|---|
| Condutor do incidente | a definir | decide os passos e registra os horários |
| Infraestrutura | a definir | Render, Neon, Vercel, GitHub (administrador da organização) |
| Google | a definir | Google Cloud (OAuth, conta de serviço) e Drive |
| Comunicação e encarregado de dados | a definir (coordenação do IMPA Tech) | fala com famílias, direção e ANPD |

## 4. Preservar as evidências

Antes de apagar, restaurar ou redeployar:

1. **Trilha de auditoria**, no console SQL do Neon (exporte o resultado para um arquivo guardado fora do repositório):
   ```sql
   SELECT created_at, actor_id, channel, action, target, metadata_json
   FROM audit_logs
   WHERE created_at >= now() - interval '30 days'
   ORDER BY created_at;
   ```
2. **Uso das chaves:**
   ```sql
   SELECT k.key_prefix, u.email, g.ip, g.network, g.user_agent,
          g.request_count, g.first_seen_at, g.last_seen_at
   FROM api_key_usage g
   JOIN api_keys k ON k.id = g.api_key_id
   JOIN users u ON u.id = k.user_id
   ORDER BY g.last_seen_at DESC;
   ```
3. **Logs do Render** do serviço `axioma-api` (aba Logs; a retenção do plano gratuito é curta, exporte logo).
4. **Logs da Vercel** do projeto (requisições e deploys).
5. **GitHub:** registro de auditoria da organização (Settings > Audit log), execuções do Actions e a lista de commits recentes na `main`.
6. **Google Cloud:** registros de auditoria da conta de serviço e histórico de versões das planilhas afetadas.
7. **Um ponto de restauração do banco** no Neon (branch ou snapshot), antes de qualquer correção de dados.

Não copie dados de alunos para chats, e-mails pessoais ou para o repositório.

## 5. Trocar os segredos

Troque só o que pode ter sido exposto, mas na dúvida troque tudo, nesta ordem. Depois de cada troca, confira que o serviço voltou (`GET /health`).

### 5.1 Render (serviço `axioma-api`)

Aba **Environment** do serviço. Salvar dispara um novo deploy.

| Segredo | Como trocar | Efeito |
|---|---|---|
| `JWT_SECRET_KEY` | Gere um valor novo: `python3 -c "import secrets; print(secrets.token_urlsafe(64))"` | Todas as sessões e os tickets de login caem. As chaves `axm_` não dependem dele |
| `DATABASE_URL` | Troque a senha no Neon (5.3) e cole a URL nova | A API reconecta no deploy |
| `GOOGLE_OAUTH_CLIENT_SECRET` | Gere no Google Cloud (5.4) e cole | O login institucional volta após o deploy |
| `GOOGLE_SERVICE_ACCOUNT_JSON_B64` | Gere uma chave nova da conta de serviço (5.4), converta com `base64` e cole | Sincronização com Sheets e importação do formulário |
| `GITHUB_READONLY_TOKEN` | Hoje nenhum código o usa (achado INF-05). Revogue o token no GitHub e apague a variável | Nenhum |
| Deploy hook | Em **Settings > Deploy Hook**, gere outro. Atualize `RENDER_DEPLOY_HOOK_URL` no GitHub (5.5) | O hook antigo deixa de funcionar |

Confira também nesta aba: `APP_ENV=production`, `DEV_AUTH_BYPASS=false`, `COOKIE_SAMESITE=lax`, `OWNER_EMAILS` preenchido e `ALLOWED_ORIGINS` só com o domínio do site. Veja quem tem acesso à conta do Render e ative a verificação em duas etapas.

### 5.2 Vercel (projeto do site)

| Item | Como trocar |
|---|---|
| `VERCEL_TOKEN` (usado pelo GitHub Actions) | Em **Account Settings > Tokens**, apague o token e crie outro. Atualize o segredo no GitHub (5.5) |
| Variáveis de ambiente do projeto | O site não guarda segredo próprio: `NEXT_PUBLIC_API_URL` e `API_INTERNAL_URL` são endereços. Se alguma variável nova tiver sido criada, marque como sensível e troque o valor |
| Acesso | Revise os membros do time e a proteção de deploys (Deployment Protection) dos previews |
| Deploy indevido | Siga [Voltar à versão anterior](../deploy-nuvem.md#voltar-à-versão-anterior), que serve também para a API no Render |

### 5.3 Neon (PostgreSQL)

1. No painel do projeto, em **Roles**, redefina a senha do usuário do banco.
2. Copie a nova URL de conexão e atualize `DATABASE_URL` no Render (5.1).
3. Se houver suspeita de alteração de dados, crie um ponto de restauração antes e compare com um ponto anterior ao incidente.
4. Revise quem tem acesso ao projeto no Neon.

### 5.4 Google Cloud e Google Workspace

| Item | Como trocar |
|---|---|
| Segredo do cliente OAuth (login institucional) | **APIs e serviços > Credenciais**, abra o cliente Web, adicione um segredo novo, atualize o Render e apague o antigo |
| Chave da conta de serviço (Sheets, Forms, Drive) | **IAM e administrador > Contas de serviço > Chaves**: crie uma chave JSON nova, atualize o Render e **apague a chave antiga** |
| Acesso ao Drive pelo GitHub Actions | Não há chave de longa duração (usa Workload Identity). Revise a condição do provedor: só o repositório `Projeto-Axioma/plataforma` e, de preferência, só a branch `main` |
| Compartilhamento | Confira com quem cada planilha de notas, de horas e de inscrições está compartilhada. A de inscrições tem dados de menores e fica restrita à coordenação e à conta de serviço, assim como o drive compartilhado dos documentos de matrícula. Nada disso deve estar como "qualquer pessoa com o link". Veja o histórico de versões das planilhas |
| Contas institucionais | Se uma conta `@impatech.edu.br` foi comprometida, peça ao administrador do Workspace para encerrar as sessões e redefinir a senha |

### 5.5 GitHub (organização `Projeto-Axioma`)

| Item | Como trocar |
|---|---|
| Segredos do Actions | **Settings > Secrets and variables > Actions**: atualize `VERCEL_TOKEN` e `RENDER_DEPLOY_HOOK_URL` com os valores novos. `VERCEL_ORG_ID` e `VERCEL_PROJECT_ID` são identificadores, não senhas |
| Tokens pessoais e chaves SSH | Cada pessoa com permissão de escrita revoga os próprios tokens e confere as chaves SSH e as sessões ativas |
| Acesso | Revise os membros da organização e os colaboradores do repositório. Remova quem saiu. Exija verificação em duas etapas |
| Commits indevidos | Reverta com um commit novo (`git revert`); não reescreva a `main`. Um segredo que foi a um repositório público está comprometido mesmo depois de apagado do histórico: troque-o |
| Actions | Veja as execuções recentes e desative os workflows de deploy enquanto investiga, se necessário |

### 5.6 Senhas de candidatos e alunos

- As senhas estão guardadas com Argon2: um vazamento do banco não as revela de imediato, mas senhas fracas podem ser quebradas.
- Se a tabela `users` pode ter sido lida, invalide as sessões (já feito pelo kill switch) e peça a troca de senha. Cada pessoa pede o link em `/recuperar-senha`, e um ADM o gera e manda para o e-mail da conta, pelo painel, em "Senhas esquecidas". Os links saem um a um: antes de avisar muita gente, combine quem vai atender os pedidos.

## 6. Investigar

Perguntas a responder com os dados da seção 4:

1. **Por onde entrou?** Chave `axm_` (canal `mcp` em `audit_logs`), sessão de alguém (canal `web`), segredo de infraestrutura (não aparece em `audit_logs`; veja Render, Neon e GitHub) ou falha de código.
2. **Desde quando?** O primeiro registro fora do padrão: `first_seen_at` de uma origem desconhecida, `auth.login` de um IP estranho, `admin.user_update` que ninguém fez.
3. **O que leu?** Uma chave só alcança a lista de rotas do documento [chaves-mcp.md](chaves-mcp.md). Uma sessão de MEMBRO ou ADM alcança dados nominais de alunos. Leituras pelo site ainda não deixam registro (achados AUZ-01 e AUZ-05): na dúvida, presuma que tudo ao alcance daquele perfil foi lido.
4. **O que alterou?** Consultas úteis:
   ```sql
   -- ações por canal e tipo no período
   SELECT channel, action, count(*) FROM audit_logs
   WHERE created_at >= '2027-01-01' GROUP BY 1, 2 ORDER BY 3 DESC;

   -- mudanças de perfil e de situação de contas
   SELECT created_at, actor_id, target, metadata_json FROM audit_logs
   WHERE action = 'admin.user_update' ORDER BY created_at DESC;

   -- alertas de chaves
   SELECT created_at, target, metadata_json FROM audit_logs
   WHERE action IN ('api_keys.anomaly', 'api_keys.leak_reported') ORDER BY created_at DESC;

   -- contas de teste que não deveriam existir em produção
   SELECT email, role, is_active FROM users WHERE email LIKE '%@dev.axioma.example';
   ```
5. **Há algo plantado?** Contas novas com perfil alto, chaves emitidas durante o incidente, planilha de turma apontando para um identificador desconhecido (`courses.sheets_spreadsheet_id`), tarefas com texto que tenta instruir agentes.

## 7. Comunicar

- **Coordenação do Projeto Axioma e direção do IMPA Tech:** no mesmo dia.
- **Encarregado de dados (DPO) do IMPA Tech:** assim que houver suspeita de acesso a dados pessoais. É ele quem decide sobre a comunicação à ANPD e aos titulares.
- **ANPD e titulares:** a LGPD (artigo 48) exige comunicar incidentes que possam trazer risco ou dano relevante. Dados de crianças e adolescentes pesam nessa avaliação. O regulamento da ANPD (Resolução CD/ANPD nº 15/2024) fixa prazo de 3 dias úteis a partir do conhecimento do incidente. **Confirme o prazo e o formulário vigentes com o encarregado**: esta frase é um lembrete, não orientação jurídica.
- **Famílias e alunos:** em linguagem simples: o que aconteceu, quais dados, o que a equipe fez e o que a pessoa deve fazer (trocar senha, desconfiar de mensagens).
- **Equipe:** o que mudou (todos precisam entrar de novo e emitir chaves novas) e o que não fazer (não reutilizar chaves antigas).

## 8. Voltar ao normal

Só depois de trocar os segredos e de saber por onde o invasor entrou:

1. Corrija a causa (ou desative a funcionalidade afetada).
2. Confira `GET /health` e o `--status` do kill switch.
3. `uv run --project api python scripts/kill_switch.py --modo off --confirmar "EU CONFIRMO"`.
4. Avise a equipe para entrar de novo e emitir chaves novas, com validade curta e somente leitura sempre que possível.
5. Acompanhe por alguns dias os alertas de chaves e a trilha de auditoria.

## 9. Depois

- Escreva um relato curto: linha do tempo, causa, impacto, o que funcionou e o que faltou.
- Abra as tarefas de correção e atualize este documento.
- Refaça o ensaio do kill switch (seção 2.2) a cada semestre e sempre que a infraestrutura mudar.

## Anexo · Onde está cada segredo

| Segredo | Onde vive | Quem o usa |
|---|---|---|
| `JWT_SECRET_KEY` | Render (gerado pelo blueprint) | API: assina sessões e tickets de login |
| `DATABASE_URL` | Render; a senha é do Neon | API e kill switch |
| `GOOGLE_OAUTH_CLIENT_ID` e `GOOGLE_OAUTH_CLIENT_SECRET` | Render; criados no Google Cloud | Login institucional |
| `GOOGLE_SERVICE_ACCOUNT_JSON_B64` | Render; a chave é da conta de serviço no Google Cloud | Sheets, Forms e Drive |
| `GITHUB_READONLY_TOKEN` | Render | Nenhum código (remover) |
| `RENDER_DEPLOY_HOOK_URL` | Segredo do GitHub Actions; gerado no Render | Workflow de deploy da API |
| `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | Segredos do GitHub Actions | Workflow de deploy do site |
| `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`, `DRIVE_FOTOS_SITE_FOLDER_IDS` | Variáveis do GitHub Actions (não são segredos) | Sincronização de fotos do Drive |
| Chaves `axm_` | Computador de cada integrante; no banco, só o hash | Agentes de IA |
| Senhas de candidatos e alunos | Banco, com Argon2 | Login por e-mail e senha |

`OWNER_EMAILS`, `ADM_EMAILS`, `SUPERVISOR_EMAILS` e `MEMBRO_EMAILS` (Render) não são segredos, mas definem quem é administrador: confira-os em todo incidente.
