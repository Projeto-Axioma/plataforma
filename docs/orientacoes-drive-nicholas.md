# Orientações de Reorganização e Segurança do Google Drive — Projeto Axioma

**Destinatário:** Nicholas Ali e Coordenação (Theo)  
**Data:** 16 de dezembro de 2026  
**Base utilizada:** Continuação direta do `plano-reorganizacao-drive-axioma.docx` (17/10/2026) — **sem refazer nada do zero**.

> **Objetivo:** Concluir a organização do Drive já iniciada em outubro, incorporar os arquivos e duplicatas que surgiram desde então e deixar a árvore de pastas e permissões pronta para integrar com a nova plataforma (`Projeto-Axioma/plataforma`) com segurança para dados de menores de idade.

---

## 1. O que Já Está Pronto e Pré-requisito de Permissão

O trabalho executado na **Parte A** em 17/10/2026 foi preservado integralmente:

- Pastas-base criadas (`00 Institucional`, `01 Divulgação e Captação`, `02 Equipe e Horas`, `_Revisar`, `Administrativo/` e `Administrativo/Termos/`).
- Padronização dos nomes das pastas de turmas e das listas de presença (`AAAA-MM-DD`).

### Passo 0 (Pré-requisito para destravar as movimentações)
Como a conta *Colaboradora* no Drive Compartilhado não tem permissão para mover arquivos entre pastas, peça ao Administrador do Drive Compartilhado (ou execute em conjunto com o Theo) a elevação temporária/permanente para o papel de **Gerente de conteúdo (Content Manager)**.

> **Importante:** Mover arquivos dentro do mesmo Drive Compartilhado **não quebra links nem altera IDs** (`drive_file_id`). Nenhum arquivo deve ser apagado diretamente nesta etapa — itens duvidosos vão para `99_Arquivo_e_Revisar/`.

---

## 2. Movimentações Pendentes (Parte B Original + Novidades Pós-17/10/2026)

### 2.1 Limpeza de Itens Novos Descobertos na Auditoria (16/12/2026)

| Item Encontrado Hoje | Problema Identificado | Ação Recomendada |
| :--- | :--- | :--- |
| **`Identidade Visual/`** (2 pastas na raiz + subpasta `Identidade Visual/Identidade Visual/`) | Pasta duplicada na raiz e aninhada dentro dela mesma com arquivos repetidos (`Arquivos SGV`, `Arquivos PNG`, `Documentos`). | Consolidar uma única cópia limpa em **`01_Identidade_Visual/`** (com subpastas `SVG/`, `PNG/`, `Documentos/`) e mover duplicatas para `99_Arquivo_e_Revisar/`. |
| **`Orientações para reorganizar o Drive/`** (em 3 locais: raiz, `Formulário/` e `_Revisar/`) | Mesma pasta replicada 3 vezes com `plano-reorganizacao-drive-axioma.docx` e `QR code - semanal.docx`. | Manter apenas 1 cópia do plano em `99_Arquivo_e_Revisar/` e mover `QR code - semanal.docx` para `04_Turmas/2026.2/01_Administrativo/`. |
| **Pasta `．/`** na raiz (ponto *fullwidth*) | Pasta vazia com caractere especial na raiz. | Conferir se está vazia e remover (ou mover para `99_Arquivo_e_Revisar/`). |
| **`Horas Extensão Período 2026.2.xlsx`** (raiz) | Planilha recente solta na raiz. | Mover para **`03_Equipe_e_Horas/`**. |
| **`Grade minicursos axioma 2027.xlsx`** (raiz) | Planejamento 2027 solto na raiz. | Mover para **`04_Turmas/2027.1/02_Minicursos/`** (ou `00_Institucional/` até abrir a pasta 2027.1). |
| **Arquivos recentes em `Turma 2026.2→2026.3/`** (`EmissaoCertificados2026.xlsx`, `CerimoniaEncerramento*`, `Roteiro_CerimoniaEncerramento2026.docx`, `CronogramaApresentacoes-Minicursos-2026-2.xlsx`) | Criados após 17/10 e ainda soltos na raiz da turma. | `EmissaoCertificados2026.xlsx` e `CerimoniaEncerramento-Liberacao-*` → **`01_Administrativo/`**; slides/roteiro/respostas da cerimônia → **`04_Eventos_e_Fotos/`**; cronograma de apresentações → **`02_Minicursos/`**. |
| **2 atalhos quebrados** (`dados_participantes` e `Matrícula no Projeto Axioma - Processo Seletivo 2026.2`) | Apontam para arquivos removidos ou sem acesso (*dangling shortcuts*). | Verificar se os arquivos originais ainda existem em outro local; caso contrário, mover os atalhos para `99_Arquivo_e_Revisar/`. |

### 2.2 Continuação das Movimentações da Parte B Original

Executar exatamente o mapeamento já levantado em `plano-reorganizacao-drive-axioma.docx`, já usando os nomes finais da árvore da Seção 3:

- **Da Raiz:**
  - `Horas de Extensão Axioma (2025.2 a 2026.1).xlsx` → `03_Equipe_e_Horas/`
  - `IMPATECH-Projeto-Axioma-Cartaz.pdf`, `IMPATECH-Projeto-Axioma-Cartaz (12:32)` e `Contatos para e-mail 2026.1.docx` → `02_Divulgacao_e_Captacao/`
  - `IMPATECH-Projeto-Axioma-Cartaz (12:11 — duplicata)` → `99_Arquivo_e_Revisar/`
  - `Formulário/` (QR codes, Esboço, Disciplinas) → `04_Turmas/2026.2/01_Administrativo/`
- **De `Arquivo – Planejamento 2025/`:**
  - `Projeto Axioma 2.0.*`, `Ofcio-EXT-01-2025...pdf`, `IMPATECH-Projeto-Axioma.zip`, `IMPATECH-Projeto-Axioma-Slides.pdf` → `00_Institucional/`
  - `Email de divulgação.docx`, `Modelo para Emails.docx`, `Contato - Escolas e Ongs.docx`, `busca por alunos...docx` → `02_Divulgacao_e_Captacao/`
  - `Inscrição alunos do IMPA TECH...`, `Horas Projeto Períodos 2025.2-2026.1.xlsx` → `03_Equipe_e_Horas/`
  - Restante da pasta (rascunhos antigos e `EPGY Vinicius Ramos 2013/`) → `99_Arquivo_e_Revisar/Planejamento_2025/`
- **De `Turma 2026.1→2026.2/`:**
  - Chamada, Regulamentos, Inscrições, Termos, `documentos para catraca.xlsx`, `Cronograma axioma 2026.1.docx` → `04_Turmas/2026.1/01_Administrativo/`
  - Atalho e rascunho `Cópia de Presença Minicursos` → `99_Arquivo_e_Revisar/`
- **De `Turma 2026.2→2026.3/`:**
  - Chamada, Regulamento, Inscrições, Processo Seletivo, `dados_alunos.xlsx` → `04_Turmas/2026.2/01_Administrativo/`
  - Todos os `TERMO DE AUTORIZAÇÃO...` → `04_Turmas/2026.2/01_Administrativo/Termos/`
  - `Cronograma Minicursos 2026.2*` → `04_Turmas/2026.2/02_Minicursos/`
  - `Contatos para e-mail 2026.2.docx` e `Slides e cartaz 2026.2/` → `02_Divulgacao_e_Captacao/`
  - `Minicursos/mover para lixeira` e atalhos redundantes de cronograma → `99_Arquivo_e_Revisar/`

---

## 3. Árvore Final Padronizada (Pronta para a Plataforma)

Esta estrutura evolui a numeração iniciada em outubro para que a API da plataforma consiga localizar pastas de turmas, fotos e planilhas-espelho de forma previsível:

```text
Drive Projeto Axioma/
├── 00_Institucional/              # Relatórios anuais, ofícios, regulamentos oficiais
├── 01_Identidade_Visual/          # SVG/, PNG/, Documentos/ (fonte única da marca)
├── 02_Divulgacao_e_Captacao/      # Captação 2027 (49 escolas), e-mails, cartazes
├── 03_Equipe_e_Horas/             # Horas de extensão por período, atas, equipe IMPA Tech
├── 04_Turmas/
│   ├── 2025.2_Piloto/
│   ├── 2026.1/
│   ├── 2026.2/
│   └── 2027.1/                    # Modelo padrão para toda nova edição:
│       ├── 01_Administrativo/     # [RESTRITO COORD.] Termos/, catraca, CIE, dados_alunos
│       ├── 02_Minicursos/         # Presenca_2027.1, Notas_2027.1, Cronograma
│       ├── 03_Cursos_Longos/      # Presenca_Longos_2027.1, Notas_Longos_2027.1
│       └── 04_Eventos_e_Fotos/    # Aula Magna, Encerramento, Fotos_Site/ (autorizadas)
└── 99_Arquivo_e_Revisar/          # Planejamento_2025/ + itens aguardando decisão do Theo
```

### Convenção Simples de Nomes daqui para frente
- Datas sempre em **`AAAA-MM-DD`** (ex.: `Presenca_Minicursos_2027-04-10.pdf`).
- Nunca criar arquivos com sufixos `(9)`, `Cópia de`, `versão final 2` ou espaços duplos — usar o histórico de versões nativo do Google Docs/Sheets.
- Em planilhas sincronizadas com a plataforma (`Presenca_*` e `Notas_*`), manter **uma única aba principal limpa**, sem abas `Cópia de Página1` nem centenas de linhas vazias.

---

## 4. Itens Pendentes para Decisão com o Theo (Parte C)

Antes de excluir qualquer arquivo em `99_Arquivo_e_Revisar/`, validar com o Theo os 6 pontos já mapeados em 17/10:

1. `Presença Minicursos 2026-08-15.pdf` vs `2026-08-29.pdf` (mesmo tamanho exato; verificar se é scan duplicado).
2. `Cópia de TERMO... MENOR` (2026.2) editada após o original — confirmar qual é a versão vigente.
3. `Regulamento` em Google Doc vs `.docx` (2026.1) — confirmar versão oficial.
4. Arquivos `"Documento sem título"` (Piloto e Arquivo 2025) — renomear ou descartar.
5. `minicursospresenca.pdf` e `cursosdensospresenca.pdf` (~2 KB) — confirmar se são modelos em branco obsoletos.
6. PDF do livro *All of Statistics* (Wasserman) dentro de Minicursos 2026.1 — avaliar remoção por direitos autorais (manter apenas referência bibliográfica no `README.md` de `Projeto-Axioma/aulas`).

---

## 5. Checklist de Segurança, Permissões e Integração com a Plataforma (B.6)

O projeto armazena dados sensíveis de **menores de idade** (CPFs em `EmissaoCertificados2026.xlsx`, e-mails e termos assinados), sujeitos à **Seção 8 do Regulamento 2026.2** (confidencialidade institucional e apagamento após 5 anos).

| Frente | Regra Obrigatória | Como Aplicar na Prática |
| :--- | :--- | :--- |
| **1. Segregação no Drive** | Pastas com CPF, termos de menores e listas de catraca não devem ficar abertas para toda a equipe ou links públicos. | Restringir **`01_Administrativo/`** (de cada turma) exclusivamente ao grupo da **Coordenação**; desativar compartilhamento *"Qualquer pessoa com o link"* em todas as pastas administrativas. |
| **2. Fotos para o Site** | Só publicar imagens com autorização de uso de imagem (conforme termo assinado). | Criar subpasta **`04_Eventos_e_Fotos/Fotos_Site/`** contendo apenas fotos já triadas e autorizadas para exibição pública na homepage. |
| **3. Separação Drive vs. GitHub** | **Zero PII em repositórios Git** (nem no `plataforma` público nem no `aulas` privado). | Nunca subir planilhas de alunos, CPFs, listas de presença, notas nominais ou termos para o GitHub. GitHub guarda apenas código (`plataforma`) e material didático (`aulas`). |
| **4. Retenção de 5 Anos (Regulamento §8)** | Dados pessoais dos alunos devem ser apagados após 5 anos do fim da turma. | Manter uma nota/metadado de expiração em cada pasta `04_Turmas/<YYYY.P>/01_Administrativo/` (ex.: `2026.2` → revisar/expurgar em **2031.2**). |
| **5. Acesso da API (Service Account)** | A plataforma em produção **não** deve usar login OAuth pessoal de nenhum membro. | Na Fase 2, criar uma **Service Account** no Google Cloud do projeto e compartilhar com o e-mail dela **apenas** as pastas necessárias (leitura/escrita nas planilhas de `02_Minicursos/` e `03_Cursos_Longos/`, leitura em `Fotos_Site/`). |
| **6. Rotatividade da Equipe** | Membros que deixam o projeto não devem manter acesso perpétuo a dados de alunos. | Ao final de cada semestre, revisar a lista de membros do Drive Compartilhado e da Org GitHub, removendo quem não continuará no projeto. |
