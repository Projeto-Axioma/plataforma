# Integração com o Google Drive

O Drive do projeto segue a estrutura de [orientacoes-drive-nicholas.md](orientacoes-drive-nicholas.md). Este guia cobre especificamente a sincronização das **fotos públicas do site** a partir das pastas `Fotos_Site` via `npm run sync:fotos`. Além disso, a API da plataforma também já implementa o envio dos [documentos de matrícula](#documentos-de-matrícula), a sincronização de notas com o Google Sheets (documentada em `docs/deploy-nuvem.md`), a [planilha das inscrições](#planilha-das-inscrições) e a importação dos perfis da equipe via Google Forms/Drive (`docs/perfis-equipe.md`). A conta de serviço usada aqui para as fotos públicas recebe acesso **somente leitura** apenas às pastas `Fotos_Site`, mantendo isolamento total de `01_Administrativo`.

## Fotos do site

No deploy, antes do `vercel build`, o workflow `vercel-deploy.yml` roda `npm run sync:fotos` (`scripts/sync-drive-photos.ts`). O script percorre os espaços de `config/media.ts`, procura nas pastas `Fotos_Site` uma imagem cujo nome começa pelo `slotCode` do espaço e grava o arquivo em `targetPath`.

Exemplo: `HERO_01 - aula de sábado.jpg` vai para o espaço `HERO_01`. Maiúsculas e minúsculas não importam, e `GALERIA_010.jpg` não serve para `GALERIA_01`.

O script recusa a foto, e o espaço fica com o arquivo que já está no repositório, quando:

- o formato não é o da extensão de `targetPath` (hoje todos os espaços esperam JPEG);
- o arquivo passa de 5 MB;
- o JPEG tem coordenadas de GPS nos metadados.

Com duas fotos para o mesmo código, vale a modificada por último. Espaço com `src: null` fica de fora. Atalho do Drive não conta: a foto precisa estar dentro da pasta.

Se faltar configuração ou credencial, ou se o Drive falhar, o deploy segue com as fotos do repositório e o job mostra um aviso.

### Pôr ou trocar uma foto

Exportar com cerca de 1600 px no lado maior e sem localização, como as fotos atuais, e começar o nome do arquivo pelo código do espaço. Para trocar uma foto, basta pôr a nova com o mesmo código: vale a mais recente. A mudança entra no site no próximo deploy (push na `main` ou execução manual do workflow).

### Tirar uma foto do site

O repositório guarda uma cópia de reserva de cada foto em `public/images/galeria/`. Para tirar uma foto do site, é preciso apagá-la da `Fotos_Site` e do repositório e depois rodar um deploy; senão o deploy publica de novo a cópia do repositório.

## Configuração

### Google Cloud

1. Num projeto do Google Cloud da instituição, ativar a Google Drive API e a IAM Service Account Credentials API. Sem a segunda, a autenticação do GitHub falha e o deploy pula a sincronização.
2. Criar a conta de serviço da plataforma (por exemplo, `axioma-site-fotos@<PROJECT_ID>.iam.gserviceaccount.com`), sem papéis de IAM no projeto e sem chave JSON.
3. Exportar `PROJECT_ID` (ID do projeto no Google Cloud) e `SA_EMAIL` (e-mail da conta de serviço), criar o pool e o provedor de Workload Identity Federation para o GitHub e liberar a conta de serviço só para este repositório:

```bash
export PROJECT_ID="<id-do-projeto-gcp>"
export SA_EMAIL="<conta-de-servico>@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud iam workload-identity-pools create github \
  --project="$PROJECT_ID" --location=global --display-name="GitHub Actions"

gcloud iam workload-identity-pools providers create-oidc plataforma \
  --project="$PROJECT_ID" --location=global --workload-identity-pool=github \
  --display-name="Projeto-Axioma/plataforma" \
  --attribute-mapping="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository,attribute.repository_owner=assertion.repository_owner" \
  --attribute-condition="assertion.repository_owner == 'Projeto-Axioma'" \
  --issuer-uri="https://token.actions.githubusercontent.com"

POOL_NAME="$(gcloud iam workload-identity-pools describe github \
  --project="$PROJECT_ID" --location=global --format='value(name)')"

gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" \
  --project="$PROJECT_ID" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/$POOL_NAME/attribute.repository/Projeto-Axioma/plataforma"
```

Os comandos seguem o README do [google-github-actions/auth](https://github.com/google-github-actions/auth).

### Drive

Compartilhar cada pasta `Fotos_Site` com o e-mail da conta de serviço, como Leitor. A conta de serviço não recebe acesso a nenhuma pasta `01_Administrativo`.

### GitHub

Em Settings > Secrets and variables > Actions > Variables. São identificadores, não segredos.

| Variável | Valor |
| --- | --- |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `projects/<número do projeto>/locations/global/workloadIdentityPools/github/providers/plataforma` |
| `GCP_SERVICE_ACCOUNT` | e-mail da conta de serviço |
| `DRIVE_FOTOS_SITE_FOLDER_IDS` | IDs das pastas `Fotos_Site`, separados por vírgula |

Os dois passos do workflow ficam desligados enquanto `GCP_WORKLOAD_IDENTITY_PROVIDER` não existir.

### Rodar localmente

Para desenvolver não é preciso: sem configuração, o site usa as fotos do repositório. Para testar a sincronização, quem tem o papel `roles/iam.serviceAccountTokenCreator` na conta de serviço gera um token de 10 minutos, sem chave:

```bash
export DRIVE_FOTOS_SITE_FOLDER_IDS="<id1>,<id2>"
export GOOGLE_OAUTH_ACCESS_TOKEN="$(curl -s -X POST \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "Content-Type: application/json" \
  -d '{"scope":["https://www.googleapis.com/auth/drive.readonly"],"lifetime":"600s"}' \
  "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/$SA_EMAIL:generateAccessToken" \
  | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>process.stdout.write(JSON.parse(s).accessToken))')"
npm run sync:fotos -- --dry-run
```

As demais variáveis do script estão no comentário do início de `scripts/sync-drive-photos.ts`.

## Planilha das inscrições

A API copia as inscrições do processo seletivo para uma planilha do Drive (`api/app/services/applications_sheets.py`). O site é a fonte: a aba `Inscrições` é reescrita a cada inscrição, mudança de situação, classificação, publicação de resultado e matrícula confirmada. Anotações da equipe vão em outra aba.

A planilha tem dados pessoais de menores. Por isso:

- é um arquivo só para as inscrições, em `04_Turmas/<edição>/01_Administrativo/`. A API recusa a planilha de horas e as de notas;
- o acesso geral fica em **Restrito**. A API confere isso a cada envio e recusa a planilha aberta ao domínio ou a qualquer pessoa com o link;
- a conta de serviço da API (`GOOGLE_SERVICE_ACCOUNT_JSON_B64`) recebe acesso de Editor **só a esse arquivo**, nunca à pasta `01_Administrativo`. Não é a mesma conta das fotos;
- só ADM vê, vincula e envia. O vínculo e os envios ficam na auditoria, sem dados de candidatos.

Para vincular, em **Painel > Seleção**, um ADM copia o e-mail da conta que aparece em "Planilha das inscrições no Drive", compartilha o arquivo com ela, cola o endereço e clica em "Vincular e enviar". Se o primeiro envio falhar, o vínculo não é gravado.

A conferência do compartilhamento usa a API do Google Drive. Se ela estiver desligada no projeto do Google Cloud, o envio acontece e a tela pede para conferir à mão.

Ao apagar dados a pedido do titular ou no fim do prazo de guarda, a linha some da aba no envio seguinte, mas continua no histórico de versões. Apague também a planilha e, se ela ainda for necessária, vincule uma nova.

## Documentos de matrícula

Os arquivos que os convocados enviam (identidade, comprovante escolar e termo) entram no banco de dados do site e seguem para uma pasta do Drive (`api/app/services/enrollment_files.py`). A cópia do banco só é apagada quando o Google confirma o recebimento. Sem pasta vinculada, ou com o Google fora do ar, o arquivo espera no banco. A conferência e o download continuam em **Painel > Matrículas** nos dois casos.

A pasta precisa ficar em um **drive compartilhado**. Contas de serviço não têm espaço próprio, e por isso o Google não as deixa criar arquivos em um Meu Drive.

São documentos de menores:

- os membros do drive compartilhado são a coordenação e a conta de serviço da API (`GOOGLE_SERVICE_ACCOUNT_JSON_B64`), que entra como **Colaborador**. Ela não é do domínio do IMPA Tech, então o drive precisa aceitar membros de fora;
- o acesso geral da pasta fica em **Restrito**. A API confere isso a cada envio e recusa a pasta aberta ao domínio ou a qualquer pessoa com o link;
- só ADM vê, vincula e envia. O vínculo e os envios ficam na auditoria, sem dados dos alunos.

Para vincular, em **Painel > Matrículas**, um ADM copia o e-mail da conta que aparece em "Documentos de matrícula no Drive", adiciona essa conta ao drive compartilhado, cola o endereço da pasta e clica em "Vincular pasta". A Google Drive API precisa estar ativada no projeto do Google Cloud.

Faça isso **antes da convocação**. O banco gratuito tem 0,5 GB para o site inteiro, e cada aluno pode enviar até 15 MB. Se os arquivos à espera passam de 300 MB, o site recusa novos documentos em vez de deixar o banco encher.

Cada arquivo leva o nome do aluno e o tipo do documento, como `Ana Lima - Documento de identidade.pdf`. Quando um documento é reenviado, a versão nova entra no mesmo arquivo do Drive, que guarda a anterior no histórico.

Ao apagar dados a pedido do titular ou no fim do prazo de guarda, apague também os arquivos no drive compartilhado e na lixeira dele.
