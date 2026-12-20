# Chaves de API e MCP (`axm_`) · proteção, monitoramento e revogação

As chaves `axm_` dão a um agente de IA o acesso do integrante que as emitiu, dentro de uma lista fechada de rotas. São o ponto mais sensível da plataforma: ficam em arquivos de configuração nos computadores pessoais da equipe, fora do controle do site. Este documento descreve o que protege uma chave, o que acontece quando ela vaza e o que ainda falta.

Achados relacionados em [auditoria.md](auditoria.md): KEY-01 a KEY-08.

## Resumo do que existe

| Requisito | Situação | Onde |
|---|---|---|
| Guardar só o hash | Já existia | `api/app/core/security.py` (`hash_api_key`), `api/app/models/api_key.py` |
| Comparação em tempo constante | Feito nesta branch | `api_key_hash_matches` em `api/app/core/security.py:190` |
| Escopo mínimo | Já existia (somente leitura por padrão; lista fechada de rotas) | `api/app/api/deps.py:33` a `:66` |
| Expiração curta por padrão | Feito: 30 dias (era 90). "Sem expiração" ainda existe (KEY-02) | `api/app/schemas/api_key.py:14`, `components/ApiKeysPanel.tsx` |
| Registro de uso (último uso, IP, user-agent, contagem) | Feito | `api/app/services/api_key_guard.py`, tabela `api_key_usage` |
| Detecção de anomalia | Feito (alerta por padrão; revogação automática opcional) | `api/app/services/api_key_guard.py` |
| Prefixo identificável para varredores | Feito: formato novo com soma de verificação | `generate_api_key` em `api/app/core/security.py:195` |
| Varredura própria no CI | Feito | `scripts/scan_segredos.py`, job `secret-scan` em `.github/workflows/ci.yml` |
| Cadastro no GitHub Secret Scanning | Pendente: depende de e-mail ao GitHub (ver abaixo) | H-07 em [tarefas-pendentes.md](tarefas-pendentes.md) |
| Limite de chamadas por chave | Feito: 120 por minuto | `api/app/api/deps.py:91`, `API_KEY_RATE_LIMIT_PER_MINUTE` |
| Revogação imediata individual | Já existia; conferida | `api/app/api/v1/api_keys.py:374` |
| Revogação em massa | Feito | `POST /api/v1/api-keys/revoke-all`, `scripts/kill_switch.py` |
| Visão para o ADM de onde a chave é usada | Feito | `GET /api/v1/api-keys/{id}/usage`, coluna "Onde é usada" no painel |

## Como a chave é guardada e conferida

- **Formato novo:** `axm_` + 36 caracteres base62 aleatórios (cerca de 214 bits) + 6 caracteres com o CRC32 do corpo. São 46 caracteres, só letras e números depois do prefixo. É a mesma receita dos tokens do GitHub (`ghp_`): prefixo próprio, corpo sem `-` nem `_` e soma de verificação. Com a soma, um varredor descarta texto parecido sem consultar ninguém.
- **Chaves antigas** (`axm_` + 43 caracteres de `token_urlsafe`) continuam válidas até expirarem: a autenticação compara só o hash.
- **No banco** fica o SHA-256 da chave e os 12 primeiros caracteres, para a pessoa reconhecer a chave no painel. Para um segredo aleatório desse tamanho, SHA-256 sem sal é o adequado: hash lento e sal servem a segredos de baixa entropia, como senhas (NIST SP 800-63B).
- **A cada requisição** a API calcula o hash, busca a linha no banco e compara em tempo constante. Não há cache: a revogação vale na requisição seguinte.

## A revogação individual é imediata de fato?

Sim.

- O botão "Revogar" chama `POST /api/v1/api-keys/{key_id}/revoke`, que grava `is_revoked = true` e confirma a transação antes de responder (`api/app/api/v1/api_keys.py:374`).
- A autenticação consulta a tabela `api_keys` em toda requisição (`api/app/api/deps.py:91`). Não existe cache em memória, na borda nem no cliente MCP.
- O painel recarrega a lista depois de revogar, e a consulta agora usa `cache: "no-store"` (`lib/api.ts`).
- Dois testes cobrem isso: `test_api_keys_lifecycle_rbac_and_revocation` (já existia) e `test_individual_revocation_is_immediate` (novo, com três chamadas seguidas após a revogação).
- No ensaio local com a API e o site rodando, a chave passou a receber 401 na chamada seguinte à revogação.

O que **não** é imediato: o modo de emergência da API (somente leitura ou manutenção) leva até `SECURITY_STATE_CACHE_SECONDS` (padrão 5 segundos) para valer em cada processo. Isso não afeta a revogação de chaves nem a invalidação de sessões.

## Registro de uso

A cada requisição autenticada por chave (`track_api_key_use`):

1. a linha da chave recebe o momento, o IP, o user-agent e o contador de usos;
2. a tabela `api_key_usage` agrega as chamadas por origem (uma linha por chave e IP, com a rede, o último user-agent, a primeira e a última vez e a contagem);
3. no máximo 50 origens são rastreadas por chave (`API_KEY_MAX_TRACKED_ORIGINS`); o excedente vai para uma linha agregada, e passar do teto já é um alerta.

Uma falha de banco nesse registro não derruba a requisição: fica contida em um SAVEPOINT e vai para o log.

O servidor `axioma-mcp` passou a se identificar com `User-Agent: axioma-mcp/<versão>`, o que separa o tráfego do agente de um `curl` ou de um script.

**Dado pessoal:** IP e user-agent de integrantes da equipe são dados pessoais. Ficam visíveis só ao dono da chave e ao ADM. O prazo de retenção ainda não foi definido (PRV-02).

## Detecção de anomalia

| Alerta | Quando dispara | Revoga com `API_KEY_ANOMALY_ACTION=revoke`? |
|---|---|---|
| `ip_novo` | Origem nunca vista, na mesma rede de uma já conhecida (/16 em IPv4, /32 em IPv6) | Não |
| `rede_nova` | Origem em uma rede nunca vista para a chave | Sim |
| `uso_apos_inatividade` | Uso depois de `API_KEY_DORMANT_DAYS` (padrão 30) sem uso | Sim |
| `origens_demais` | Mais origens distintas que o teto | Sim |
| `pico_de_chamadas` | A chave estourou o limite por minuto | Não (a chamada recebe 429) |
| `chave_revogada_em_uso` | Alguém apresentou uma chave já revogada | Não se aplica |

- A primeira origem de uma chave vira a referência e não gera alerta. Chaves emitidas antes desta mudança não geram alerta no primeiro uso depois do deploy.
- Cada alerta vira um registro em `audit_logs` com a ação `api_keys.anomaly` e o canal `mcp`, incrementa `anomaly_count` na chave e aparece no painel. Alertas iguais da mesma origem são agrupados em um por hora.
- **Padrão: só alertar.** A revogação automática é opcional porque "rede nova" acontece em situações legítimas (casa e faculdade, celular como roteador). Com `API_KEY_ANOMALY_ACTION=revoke`, a própria requisição suspeita já recebe 401 e a pessoa precisa emitir outra chave.
- **"Região"** é aproximada pela rede do IP. Não há base de geolocalização: exigiria um arquivo GeoIP ou um cabeçalho do provedor de borda. Está descrito como melhoria na tarefa T-16.
- **Tentativa de uso de chave revogada** é o sinal mais forte de vazamento: quem a usa é alguém que não soube da revogação.

**Limite importante (KEY-04):** tudo isso depende de a API enxergar o IP real. Com `TRUSTED_PROXY_HOPS=0` (padrão), ela vê o IP do proxy do Render e nenhuma origem parece nova. É preciso ajustar a variável no Render e conferir pelo painel.

## Limite de chamadas

- 120 chamadas por minuto por chave (`API_KEY_RATE_LIMIT_PER_MINUTE`; 0 desliga). Acima disso, 429 com `Retry-After`.
- O contador vive na memória do processo. Com mais de uma instância da API, cada uma conta em separado; com reinício, zera. Para o plano atual do Render (uma instância) é suficiente. Para crescer, trocar o armazenamento por Redis ou PostgreSQL mantendo a interface de `api/app/core/rate_limit.py`.

## Quando uma chave vaza

Em ordem do mais rápido para o mais amplo:

1. **O dono revoga** no painel (`/painel/chaves`, botão "Revogar"), ou todas de uma vez ("Revogar todas as minhas").
2. **Qualquer pessoa que tenha a chave em mãos a revoga**, sem login:
   ```bash
   curl -X POST https://<api>/api/v1/api-keys/report-leak \
     -H 'Content-Type: application/json' -d '{"key":"axm_..."}'
   ```
   A resposta é sempre a mesma (`{"status":"recebido"}`), para a rota não servir de teste de validade. É a rota que o CI chama e a que um webhook do GitHub chamaria.
3. **O CI revoga sozinho:** o job `secret-scan` roda `scripts/scan_segredos.py` em cada push e pull request. Se achar uma chave `axm_` no código ou no histórico, o job falha e, com a variável `AXIOMA_API_URL` configurada no repositório, envia a chave à rota acima.
4. **O ADM revoga as chaves de uma pessoa ou de toda a equipe:** botão "Revogar todas da equipe" na visão "Todas da equipe", ou `POST /api/v1/api-keys/revoke-all` com `{"user_id": "..."}` ou `{"all_users": true}`.
5. **Sem acesso ao site:** `scripts/kill_switch.py`, direto no banco ([resposta-a-incidente.md](resposta-a-incidente.md)).

Toda revogação fica na trilha de auditoria com o motivo (`manual`, `revogacao_em_massa`, `anomalia_detectada`, `vazamento_reportado` ou o texto passado ao kill switch).

## O que uma chave vazada alcança

- **Leitura:** quem é o dono (`/auth/me`, com nome e e-mail), edições, dashboard agregado, tarefas e horas da equipe (com nomes e e-mails de integrantes, ver KEY-06) e os resumos de `/api/v1/mcp/*` (agregados e pseudônimos `ALUNO-XXXXXXXX`).
- **Escrita** (só chaves `read_write` de ADM ou MEMBRO): criar e editar tarefas, lançar horas de extensão em nome do dono.
- **Não alcança:** nomes, e-mails, documentos, notas nominais ou frequência nominal de alunos; inscrições; contas de usuário; outras chaves; auditoria.
- **Riscos residuais:** reidentificação em turmas pequenas (KEY-05) e texto de tarefas usado para manipular o agente de outra pessoa (KEY-03).

## Varredores de segredo

### No CI (feito)

`scripts/scan_segredos.py` usa só a biblioteca padrão do Python. Reconhece:

- chaves `axm_` no formato novo, conferindo a soma de verificação (praticamente sem falso positivo);
- chaves `axm_` no formato antigo, pelo padrão de 43 caracteres;
- padrões comuns de outros provedores: chave privada PEM, chave e segredo do Google, token do GitHub, chave da AWS, chave e deploy hook do Render, token do npm e do Slack, JWT, URL de banco com senha.

O valor encontrado nunca é impresso inteiro. Uma linha com o marcador `gitleaks:allow` é ignorada (para valores fictícios de teste).

Para ativar a revogação automática: em **Settings > Secrets and variables > Actions > Variables**, criar `AXIOMA_API_URL` com a URL pública da API. É uma variável, não um segredo.

### Na máquina de cada pessoa (opcional)

`.gitleaks.toml` na raiz traz as regras das chaves `axm_`:

```bash
gitleaks git --config .gitleaks.toml     # histórico inteiro
gitleaks dir --config .gitleaks.toml .   # arquivos atuais
```

Observação da pesquisa de 19/12/2026: a action oficial `gitleaks/gitleaks-action` exige licença para contas de organização (a chave é gratuita em gitleaks.io); o binário é livre. Por isso o CI usa o script próprio.

### GitHub Secret Scanning

O que vale para este repositório, segundo a documentação lida em 19/12/2026:

1. **Secret scanning e push protection nativos** são gratuitos em repositório público, mas **estão desligados aqui** (CI-01). Ligar em **Settings > Advanced Security**. Eles só detectam padrões de provedores parceiros: uma chave `axm_` **não** é detectada.
2. **Padrões personalizados (custom patterns)** exigem o produto pago GitHub Secret Protection, vendido para os planos Team e Enterprise. Pela tabela de recursos, não estão disponíveis em repositório público de organização gratuita. Se a organização vier a ter o produto, o padrão é `axm_[0-9A-Za-z]{42}`, com um exemplo de teste gerado pelo próprio site.
3. **Programa de parceiros** (é o que faz o GitHub varrer **todos** os repositórios públicos do mundo atrás de chaves `axm_` e avisar a plataforma):
   - escrever para `secret-scanning@github.com` pedindo a entrada no programa;
   - o GitHub envia os termos e pede: nome do tipo de segredo, a expressão regular, uma conta de teste no serviço e a URL de um endpoint HTTPS público que receba `POST`;
   - o endpoint recebe uma lista JSON de objetos com `token`, `type`, `url` e `source`, e deve conferir a assinatura (cabeçalhos `Github-Public-Key-Identifier` e `Github-Public-Key-Signature`, ECDSA P-256 com SHA-256 sobre o corpo bruto, chaves públicas em `https://api.github.com/meta/public_keys/secret_scanning`);
   - a rota `report-leak` já faz a revogação. Falta um endpoint que confira a assinatura do GitHub e repasse cada `token` a ela (tarefa T-16, só depois de o GitHub aceitar o pedido);
   - **não sei se um projeto universitário é aceito:** a documentação não traz critério de porte. O formato novo da chave atende às recomendações do programa (prefixo único, alta entropia, soma de verificação de 32 bits).

## Orientações para quem usa uma chave

- A chave vai na variável de ambiente `AXIOMA_API_KEY` do cliente MCP. Nunca em repositório, captura de tela, chat ou argumento de linha de comando.
- Prefira **somente leitura**. Use leitura e escrita só no agente que realmente lança tarefas e horas.
- Uma chave por aparelho ou cliente, com rótulo que diga onde está ("Claude Desktop · notebook"). Assim a coluna "Onde é usada" faz sentido e dá para revogar só uma.
- Se a chave apareceu em qualquer lugar público, mesmo por segundos: revogue. Robôs testam chaves expostas em poucos minutos.
- Confira de vez em quando a coluna "Onde é usada". Origem que você não reconhece: revogue e avise um ADM.
- O texto que o agente lê nas tarefas e nas horas é escrito por várias pessoas. Não deixe o agente executar o que estiver escrito ali sem a sua confirmação.

## Variáveis de configuração novas (API)

| Variável | Padrão | Efeito |
|---|---|---|
| `TRUSTED_PROXY_HOPS` | `0` | Quantos proxies confiáveis há na frente da API. Define de onde sai o IP do cliente |
| `API_KEY_RATE_LIMIT_PER_MINUTE` | `120` | Limite por chave; `0` desliga |
| `API_KEY_DORMANT_DAYS` | `30` | Dias sem uso para o alerta de inatividade |
| `API_KEY_MAX_TRACKED_ORIGINS` | `50` | Teto de origens rastreadas por chave |
| `API_KEY_ANOMALY_ACTION` | `alert` | `alert` ou `revoke` |
| `LOGIN_MAX_FAILURES` | `10` | Falhas de login por par (e-mail, IP) na janela |
| `LOGIN_IP_MAX_FAILURES` | `0` | Falhas por IP; só ligar depois de acertar `TRUSTED_PROXY_HOPS` |
| `LOGIN_FAILURE_WINDOW_MINUTES` | `15` | Janela dos limites de login e de recuperação de senha |
| `PASSWORD_RESET_MAX_REQUESTS` | `5` | Pedidos de recuperação por par (e-mail, IP) na janela |
| `MAINTENANCE_MODE` | `off` | `off`, `read_only` ou `maintenance`; soma-se ao modo gravado no banco |
| `SECURITY_STATE_CACHE_SECONDS` | `5` | Tempo de cache do modo de emergência lido do banco |
| `ENABLE_API_DOCS` | sem valor | Liga `/docs` fora de development |
| `MAX_REQUEST_BODY_BYTES` | upload + 1 MiB | Tamanho máximo do corpo; `0` desliga |

Nenhuma delas é obrigatória: os padrões mantêm o comportamento descrito neste documento.
