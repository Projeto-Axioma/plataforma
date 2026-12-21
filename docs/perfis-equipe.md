# Perfis da página Equipe

A página `/equipe` mostra coordenação, professores, organização, fundadores e ex-membros. Os perfis vêm de um formulário do Google, passam pela revisão dos ADMs (Theo e Bandeira) no painel e só então aparecem no site. Ninguém edita o próprio perfil: quem quiser corrigir algo responde ao formulário de novo ou fala com os ADMs.

## Fluxo

1. A pessoa responde ao formulário "Perfil na página Equipe do site do Projeto Axioma": nome, situação na equipe, funções, períodos, dois textos curtos, link opcional, até duas fotos (as duas são opcionais e uma basta) e a autorização de uso. O formulário exige login no Google porque recebe arquivos.
2. Um ADM abre `/painel/equipe` e clica em **Importar respostas do formulário**. A API lê as respostas pela Forms API, baixa as fotos pelo Drive e grava tudo no PostgreSQL. As fotos são convertidas para JPEG com no máximo 960 px no maior lado, sem EXIF (o GPS sai junto) e com a orientação corrigida. Na entrada, a API aceita até 10 MB (o mesmo limite das perguntas do formulário); fotos JPEG, inclusive as HDR de iPhone e Android (que o Pillow abre como MPO), são decodificadas já reduzidas e podem ter até 89 megapixels, e PNG e WEBP, até 16 megapixels.
   - E-mail sem perfil: cria um perfil **aguardando revisão**.
   - E-mail que já tem perfil: guarda a resposta como nova versão. O perfil não muda até um ADM clicar em **Aplicar esta versão**, depois de comparar o texto atual com o enviado.
   - Resposta já importada: é ignorada. Importar várias vezes não duplica nada.
   - Resposta sem a autorização marcada: é descartada sem guardar dado nenhum.
3. O ADM revisa o texto, escolhe a seção e a ordem, troca fotos se precisar e clica em **Publicar no site**. Se uma foto enviada pelo formulário não entrou na importação, o painel mostra **Buscar no formulário**, que baixa de novo as fotos que faltam (só preenche posições vazias). **Ocultar do site** tira o perfil da página sem apagar os dados.
4. A página `/equipe` busca os perfis publicados e se refaz no máximo a cada 10 minutos. Se a API não responder (por exemplo, enquanto o serviço do Render acorda), o Next continua servindo a última versão boa da página e tenta de novo na visita seguinte.

Com uma foto só, de qualquer um dos dois campos, a API usa a mesma foto no cartão e na bio.

Sem nenhum perfil publicado, a página usa `config/team.ts`. Com perfis publicados, os espaços reservados somem, e quem está em `config/team.ts` só aparece nas seções que a API ainda não preencheu.

## Auditoria

Toda alteração grava uma linha em `audit_logs` com quem fez, o quê e quando:

| Ação | Quando acontece |
|---|---|
| `equipe.importar_formulario` | Cada importação, com os totais (canal `sync`) |
| `equipe.perfil_criado_pelo_formulario` | Perfil novo vindo do formulário (canal `sync`) |
| `equipe.perfil_criado` | Cadastro manual por um ADM |
| `equipe.perfil_editado` | Edição no painel, só com os nomes dos campos alterados |
| `equipe.envio_aplicado` | Nova versão do formulário aplicada a um perfil |
| `equipe.perfil_publicado` / `equipe.perfil_ocultado` | Mudança de visibilidade |
| `equipe.foto_trocada` / `equipe.foto_removida` | Mudança de foto (só o hash, nunca a imagem) |
| `equipe.fotos_buscadas_no_formulario` | Fotos que faltavam buscadas de novo no formulário (tipos e número de erros) |
| `equipe.perfil_excluido` | Exclusão; guarda só o identificador do perfil |

## Rotas da API

Públicas (sem login):

| Método | Rota | Uso |
|---|---|---|
| GET | `/api/v1/equipe` | Perfis publicados, sem e-mail nem dados de revisão |
| GET | `/api/v1/equipe/fotos/{id}/{versão}` | Foto de perfil publicado; a versão muda quando a foto muda, então o cache é longo |

Só ADM (sessão do painel):

| Método | Rota | Uso |
|---|---|---|
| GET | `/api/v1/admin/equipe?status=` | Lista perfis (`pendente`, `publicado`, `oculto`) |
| POST | `/api/v1/admin/equipe` | Cadastro manual (exige `consent_confirmed: true`) |
| POST | `/api/v1/admin/equipe/importar` | Importa as respostas do formulário |
| GET | `/api/v1/admin/equipe/{id}` | Perfil com fotos e envios do formulário |
| PATCH | `/api/v1/admin/equipe/{id}` | Edita campos |
| POST | `/api/v1/admin/equipe/{id}/publicar` | Publica (exige nome, texto sobre o Axioma e autorização) |
| POST | `/api/v1/admin/equipe/{id}/ocultar` | Tira do site |
| DELETE | `/api/v1/admin/equipe/{id}` | Exclui o perfil, as fotos e os envios |
| PUT / DELETE | `/api/v1/admin/equipe/{id}/fotos/{institucional\|livre}` | Troca ou remove uma foto |
| POST | `/api/v1/admin/equipe/{id}/fotos/formulario` | Busca no formulário as fotos que faltam no perfil |
| POST | `/api/v1/admin/equipe/envios/{id}/aplicar` | Aplica uma nova versão enviada pelo formulário |
| GET | `/api/v1/admin/equipe/fotos/{id}` | Foto para revisão, inclusive de perfil não publicado |

## Ferramentas do `axioma-mcp`

O MCP é um cliente fino da API: cada ferramenta chama uma rota acima, com a chave pessoal do ADM, e a API continua sendo quem valida permissão e grava a auditoria.

| Ferramenta | Rota |
|---|---|
| `importar_respostas_formulario_equipe` | `POST /admin/equipe/importar` |
| `listar_perfis_equipe` | `GET /admin/equipe` |
| `ver_perfil_equipe` | `GET /admin/equipe/{id}` |
| `editar_perfil_equipe` | `PATCH /admin/equipe/{id}` |
| `aplicar_envio_equipe` | `POST /admin/equipe/envios/{id}/aplicar` |
| `publicar_perfil_equipe` / `ocultar_perfil_equipe` | `POST /admin/equipe/{id}/publicar` e `/ocultar` |

Regras para o MCP:

- `listar_perfis_equipe` não devolve `contact_email`; o e-mail aparece só em `ver_perfil_equipe`, um perfil por vez.
- Publicar, ocultar e aplicar envio pedem confirmação explícita no agente antes da chamada.
- Exclusão e troca de foto ficam fora do MCP e são feitas no painel.
- Quando a autenticação por chave pessoal existir, as rotas devem gravar `channel="mcp"` nas chamadas feitas com chave. Hoje as rotas de edição gravam `web`, e a importação grava `sync`.

## Configuração

### Google Cloud (uma vez)

A importação usa a mesma conta de serviço da sincronização com o Google Sheets (`GOOGLE_SERVICE_ACCOUNT_JSON_B64`). Se ela já existe, faltam só os passos 1 e 3.

1. No projeto do Google Cloud dessa conta, ative a **Google Forms API** e a **Google Drive API**.
2. Se ainda não houver conta de serviço, crie uma sem nenhum papel no projeto e gere uma chave JSON.
3. Compartilhe o formulário com o e-mail da conta de serviço (o Forms só oferece acesso de editor; a API usa escopos somente leitura) e a pasta "Perfil na página Equipe do site do Projeto Axioma (File responses)" como leitor. Não compartilhe nenhuma outra pasta, em especial as de `01_Administrativo`.

Se a criação de chave estiver bloqueada (organizações do Google Cloud criadas a partir de maio de 2024 vêm com `iam.disableServiceAccountKeyCreation` ativa) ou se o domínio não deixar compartilhar com a conta de serviço, há duas saídas: criar o projeto numa conta fora da organização ou pedir ao administrador do domínio uma exceção. Se nenhuma for possível, a alternativa é um Apps Script no próprio formulário que envia cada resposta para a API; essa rota ainda não existe.

### Render (API)

| Variável | Valor |
|---|---|
| `TEAM_FORM_ID` | O trecho entre `/forms/d/` e `/edit` no endereço de edição do formulário |
| `GOOGLE_SERVICE_ACCOUNT_JSON_B64` | A chave JSON da conta de serviço em base64 (a mesma do Sheets; `GOOGLE_SERVICE_ACCOUNT_JSON` com o JSON puro também funciona) |

A chave nunca entra no Git, nem em `.env` versionado. Sem `TEAM_FORM_ID`, o botão de importação responde que a integração está desligada; o resto do painel funciona normalmente, inclusive o cadastro manual. A migração `0004_team_profiles` roda sozinha no deploy (`alembic upgrade head` no `entrypoint.sh`).

### Vercel (site)

Nada novo. A página busca os perfis direto na API (`API_INTERNAL_URL` ou `NEXT_PUBLIC_API_URL`, a mesma regra do proxy em `next.config.ts`), e as fotos passam diretamente pelo proxy `/api/backend` com `unoptimized`, já que a API entrega JPEGs otimizados (até 960 px) com cache imutável.

## Privacidade e pedidos de retirada

- O e-mail de contato fica no banco e no painel dos ADMs. A rota pública não devolve e-mail, identificador interno nem datas de revisão.
- A rota pública só serve fotos de perfis publicados. Fotos de perfis pendentes ou ocultos saem só pela rota de ADM, sem cache.
- O formulário precisa continuar num **Meu Drive**: o Google Forms não aceita upload de arquivo em formulário guardado num drive compartilhado.
- As fotos originais continuam na pasta "(File responses)" do dono do formulário. Num pedido de retirada, o ADM exclui o perfil no painel, apaga a resposta no Google Forms e apaga os arquivos da pessoa nessa pasta.

## Limitações conhecidas

- Fotos HEIC (formato padrão do iPhone) não são aceitas: a importação informa o erro e o ADM pede a foto em JPG ou PNG, ou converte e envia pelo painel.
- Depois de publicar, a página leva até 10 minutos para mostrar a mudança.
- Se uma pergunta do formulário mudar de título, a importação para e diz qual pergunta não encontrou. Os títulos esperados ficam em `FORM_QUESTIONS`, em `api/app/services/team_form_import.py`.

## Testes

```bash
cd api && uv run pytest tests/test_team_profiles.py -q
```

Os testes usam um formulário falso, sem rede: importação repetida, nova versão pendente, resposta sem autorização, pergunta renomeada, publicação, cache das fotos, fotos HDR e de alta resolução, foto única nas duas posições, busca de fotos que faltaram e permissões.
