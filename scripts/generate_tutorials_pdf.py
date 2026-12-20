#!/usr/bin/env python3
"""Gera os manuais oficiais em PDF (TUTORIAL_SITE.pdf e TUTORIAL_AGENTES_MCP.pdf)
na raiz do repositório usando WeasyPrint e a identidade visual Compasso do Projeto Axioma.
"""

from __future__ import annotations

import html
import subprocess
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BRAND_DIR = ROOT_DIR / "public" / "brand"
AXIOMA_WORDMARK = (BRAND_DIR / "axioma-wordmark.svg").as_uri()
IMPATECH_LOGO = (BRAND_DIR / "impatech-logo-oficial.png").as_uri()

SHARED_CSS = """
@page {
  size: A4;
  margin: 22mm 16mm 20mm 16mm;
  @top-left {
    content: "PROJETO AXIOMA · IMPA TECH";
    font-family: "Inter", "DejaVu Sans", sans-serif;
    font-size: 7.5pt;
    font-weight: 600;
    letter-spacing: 0.08em;
    color: #335c67;
    white-space: nowrap;
    padding-bottom: 4pt;
    margin-bottom: 6pt;
  }
  @top-right {
    content: string(doc-short-title);
    font-family: "Inter", "DejaVu Sans", sans-serif;
    font-size: 7.5pt;
    color: #335c67;
    white-space: nowrap;
    padding-bottom: 4pt;
    margin-bottom: 6pt;
  }
  @bottom-left {
    content: "extensao@impatech.edu.br · Plataforma Digital (Ciclo 2027.1+)";
    font-family: "Inter", "DejaVu Sans", sans-serif;
    font-size: 7.5pt;
    color: #5c6f75;
    white-space: nowrap;
    padding-top: 4pt;
  }
  @bottom-right {
    content: "Página " counter(page) " de " counter(pages);
    font-family: "Inter", "DejaVu Sans", sans-serif;
    font-size: 7.5pt;
    font-weight: 600;
    color: #335c67;
    white-space: nowrap;
    padding-top: 4pt;
  }
}

@page :first {
  margin: 14mm 16mm 18mm 16mm;
  @top-left { content: none; }
  @top-right { content: none; }
}

* {
  box-sizing: border-box;
}

body {
  font-family: "Inter", "DejaVu Sans", sans-serif;
  font-size: 9.5pt;
  line-height: 1.5;
  color: #142227;
  margin: 0;
  padding: 0;
}

.doc-title-string {
  string-set: doc-short-title attr(data-short);
}

.cover {
  background-color: #efebe3;
  border: 1pt solid #d7cfc2;
  border-radius: 0 24pt 0 0;
  padding: 20pt 22pt 22pt 22pt;
  margin-bottom: 16pt;
}

.brand-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12pt;
  margin-bottom: 16pt;
  padding-bottom: 12pt;
  border-bottom: 1pt solid #d7cfc2;
}

.brand-bar img.axioma-logo {
  height: 28pt;
  width: auto;
}

.brand-bar img.impa-logo {
  height: 34pt;
  width: auto;
}

.axis-stripe {
  display: flex;
  height: 4pt;
  margin: 0 0 14pt 0;
  border-radius: 2pt;
  overflow: hidden;
}

.axis-stripe span {
  flex: 1;
}

.axis-mat { background-color: #c3e7f1; }
.axis-comp { background-color: #4f957e; }
.axis-dados { background-color: #e09f3e; }
.axis-fis { background-color: #9e2a2b; }

.eyebrow {
  font-size: 8pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: #335c67;
  margin: 0 0 6pt 0;
}

h1.cover-title {
  font-family: "Inter Display", "Inter", "DejaVu Sans", sans-serif;
  font-size: 21pt;
  line-height: 1.18;
  font-weight: 700;
  color: #142227;
  margin: 0 0 8pt 0;
}

.cover-subtitle {
  font-size: 10pt;
  color: #335c67;
  margin: 0 0 14pt 0;
}

.meta-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8pt;
}

.meta-pill {
  background-color: #f8f5ef;
  border: 0.75pt solid #d7cfc2;
  border-radius: 0 8pt 0 0;
  padding: 5pt 9pt;
  font-size: 8pt;
  color: #142227;
}

.meta-pill strong {
  color: #335c67;
}

h2 {
  font-family: "Inter Display", "Inter", "DejaVu Sans", sans-serif;
  font-size: 13pt;
  font-weight: 700;
  color: #335c67;
  border-bottom: 1.25pt solid #519cab;
  padding-bottom: 3.5pt;
  margin: 14pt 0 6pt 0;
  page-break-after: avoid;
  break-after: avoid;
}

h3 {
  font-family: "Inter Display", "Inter", "DejaVu Sans", sans-serif;
  font-size: 10pt;
  font-weight: 700;
  color: #142227;
  margin: 9pt 0 3.5pt 0;
  page-break-after: avoid;
  break-after: avoid;
}

p {
  margin: 0 0 7pt 0;
}

ul, ol {
  margin: 4pt 0 9pt 0;
  padding-left: 16pt;
}

li {
  margin-bottom: 3.5pt;
}

code {
  font-family: "DejaVu Sans Mono", monospace;
  font-size: 8.2pt;
  background-color: #efebe3;
  color: #142227;
  padding: 1pt 3.5pt;
  border-radius: 3pt;
  white-space: nowrap;
}

pre {
  font-family: "DejaVu Sans Mono", monospace;
  font-size: 7.7pt;
  line-height: 1.38;
  background-color: #f8f5ef;
  border: 0.75pt solid #d7cfc2;
  border-left: 3pt solid #335c67;
  border-radius: 0 10pt 0 0;
  padding: 7pt 10pt;
  margin: 4pt 0 8pt 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  break-inside: avoid;
  page-break-inside: avoid;
}

pre code {
  white-space: pre-wrap;
  padding: 0;
  background-color: transparent;
}

.card {
  background-color: #f8f5ef;
  border: 0.75pt solid #d7cfc2;
  border-radius: 0 14pt 0 0;
  padding: 9pt 11pt;
  margin: 6pt 0 8pt 0;
  break-inside: avoid;
  page-break-inside: avoid;
}

.callout {
  background-color: #f8f5ef;
  border: 0.75pt solid #d7cfc2;
  border-left: 3.5pt solid #519cab;
  border-radius: 0 12pt 0 0;
  padding: 8pt 10pt;
  margin: 6pt 0 8pt 0;
  break-inside: avoid;
  page-break-inside: avoid;
}

.callout.warn {
  border-left-color: #9e2a2b;
  background-color: #fbf4f2;
}

.callout.tip {
  border-left-color: #4f957e;
  background-color: #f4f8f5;
}

.callout-title {
  font-weight: 700;
  color: #335c67;
  margin-bottom: 3pt;
  font-size: 9pt;
}

.callout.warn .callout-title {
  color: #9e2a2b;
}

.callout.tip .callout-title {
  color: #326b58;
}

.two-col {
  display: flex;
  gap: 10pt;
  margin: 6pt 0 10pt 0;
}

.two-col > .card {
  flex: 1;
  margin: 0;
}

table {
  width: 100%;
  border-collapse: collapse;
  margin: 7pt 0 11pt 0;
  font-size: 8.6pt;
}

thead {
  display: table-header-group;
}

tr {
  break-inside: avoid;
  page-break-inside: avoid;
}

th {
  background-color: #335c67;
  color: #ffffff;
  font-weight: 600;
  text-align: left;
  padding: 5pt 6.5pt;
  border: 0.5pt solid #335c67;
}

td {
  background-color: #f8f5ef;
  padding: 4.5pt 6.5pt;
  border: 0.5pt solid #d7cfc2;
  vertical-align: top;
}

tbody tr:nth-child(even) td {
  background-color: #efebe3;
}

.badge {
  display: inline-block;
  font-size: 7.5pt;
  font-weight: 700;
  padding: 1.5pt 6pt;
  border-radius: 99pt;
  background-color: #efebe3;
  color: #335c67;
  border: 0.5pt solid #c9c0b2;
}

.flow-strip {
  display: flex;
  align-items: stretch;
  gap: 6pt;
  margin: 8pt 0 12pt 0;
  break-inside: avoid;
  page-break-inside: avoid;
}

.flow-box {
  flex: 1;
  background-color: #f8f5ef;
  border: 0.75pt solid #519cab;
  border-radius: 0 10pt 0 0;
  padding: 7pt 8pt;
  font-size: 8.2pt;
}

.flow-box strong {
  display: block;
  color: #335c67;
  margin-bottom: 2pt;
}

.flow-arrow {
  display: flex;
  align-items: center;
  font-weight: 700;
  color: #519cab;
  font-size: 11pt;
}

.page-break {
  page-break-before: always;
  break-before: page;
}
"""


def _render_cover(
    *,
    short_title: str,
    eyebrow: str,
    title: str,
    subtitle: str,
    meta_items: list[tuple[str, str]],
) -> str:
    pills = "".join(
        f'<div class="meta-pill"><strong>{html.escape(k)}:</strong> {html.escape(v)}</div>'
        for k, v in meta_items
    )
    return f"""
    <div class="doc-title-string" data-short="{html.escape(short_title)}"></div>
    <header class="cover">
      <div class="brand-bar">
        <img class="axioma-logo" src="{AXIOMA_WORDMARK}" alt="Projeto Axioma" />
        <img class="impa-logo" src="{IMPATECH_LOGO}" alt="IMPA Tech" />
      </div>
      <div class="axis-stripe">
        <span class="axis-mat"></span>
        <span class="axis-comp"></span>
        <span class="axis-dados"></span>
        <span class="axis-fis"></span>
      </div>
      <p class="eyebrow">{html.escape(eyebrow)}</p>
      <h1 class="cover-title">{html.escape(title)}</h1>
      <p class="cover-subtitle">{html.escape(subtitle)}</p>
      <div class="meta-grid">{pills}</div>
    </header>
    """


def build_site_tutorial_html() -> str:
    cover = _render_cover(
        short_title="Manual Oficial da Plataforma Digital",
        eyebrow="Documento Oficial · Guia do Usuário",
        title="Manual de Uso da Plataforma Digital — Projeto Axioma",
        subtitle=(
            "Passo a passo completo para visitantes, candidatos, alunos aprovados, "
            "equipe docente/operacional, supervisão acadêmica e coordenação (ADM)."
        ),
        meta_items=[
            ("Ciclo", "2027.1+"),
            ("Instituição", "IMPA Tech · Projeto Axioma"),
            ("Contato oficial", "extensao@impatech.edu.br"),
            ("Repositório", "Projeto-Axioma/plataforma"),
        ],
    )

    body = f"""
    {cover}

    <div class="card">
      <h3>Mapa rápido dos cinco perfis da plataforma</h3>
      <table>
        <thead>
          <tr>
            <th>Perfil</th>
            <th>Quem utiliza</th>
            <th>Forma de login</th>
            <th>Módulos liberados em <code>/painel</code></th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><span class="badge">Público</span></td>
            <td>Candidatos ao processo seletivo</td>
            <td>E-mail e senha em <code>/cadastro</code> e <code>/entrar</code></td>
            <td>Inscrição, prova on-line de 3h, resultado e envio da matrícula</td>
          </tr>
          <tr>
            <td><span class="badge">Aluno</span></td>
            <td>Estudantes matriculados (após validação)</td>
            <td>Mesma conta de candidato</td>
            <td>Check-in QR aos sábados, frequência (75%), notas, gabaritos e materiais</td>
          </tr>
          <tr>
            <td><span class="badge">Membro</span></td>
            <td>Professores, monitores e colaboradores</td>
            <td>Google OAuth com conta <code>@impatech.edu.br</code></td>
            <td>Matrículas, turmas, chamada 1-toque/QR, notas &amp; Sheets, tarefas/horas e chaves MCP</td>
          </tr>
          <tr>
            <td><span class="badge">Supervisor</span></td>
            <td>Supervisão acadêmica e institucional</td>
            <td>Google OAuth institucional</td>
            <td>Leitura em seleção/turmas/tarefas, Dashboard estatístico e chaves MCP (somente leitura)</td>
          </tr>
          <tr>
            <td><span class="badge">ADM</span></td>
            <td>Coordenação geral do projeto</td>
            <td>Google OAuth institucional</td>
            <td>Acesso completo, gestão de equipe/papéis, Dashboard, Auditoria e todas as chaves MCP</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="callout warn">
      <div class="callout-title">Regra crítica de login — Equipe vs. Candidatos</div>
      <p>Professores, monitores, supervisores e ADMs <strong>não devem criar conta no formulário comum de candidato</strong> com e-mail <code>@impatech.edu.br</code>. O formulário local em <code>/cadastro</code> bloqueia domínios institucionais para evitar criação acidental como visitante. A equipe entra sempre pelo botão <strong>Entrar com Google</strong> usando a conta institucional cadastrada pela coordenação.</p>
    </div>

    <h2>1. Site Público e Divulgação</h2>
    <p>As páginas públicas funcionam sem autenticação e concentram todas as informações oficiais do Projeto Axioma:</p>
    <ul>
      <li><strong>Página inicial (<code>/</code>):</strong> apresentação do projeto, história, fotografia da turma e atalhos para conhecer os cursos, a equipe e a chamada aberta.</li>
      <li><strong>Sobre (<code>/sobre</code>):</strong> missão, formato dos sábados letivos presenciais no IMPA Tech e funcionamento dos dois formatos de formação.</li>
      <li><strong>Catálogo de Cursos (<code>/catalogo</code>):</strong> lista os <strong>19 minicursos</strong> e os <strong>3 cursos longos</strong> sincronizados com o acervo <code>Projeto-Axioma/aulas</code>, grade anual por semestre, formatos de aula e indicador de abstração de 0 a 10.</li>
      <li><strong>Equipe (<code>/equipe</code>):</strong> apresenta coordenação, docentes e organização com foto e descrição curta. Os dados são atualizados via integração com o Google Forms / Drive pela coordenação.</li>
      <li><strong>Seleção (<code>/selecao</code>) e Contato (<code>/contato</code>):</strong> regras vigentes da Chamada 2027.1 (25 vagas por minicurso, 10 por curso longo) e canal oficial <code>extensao@impatech.edu.br</code>.</li>
    </ul>

    <h2>2. Jornada do Candidato e do Aluno</h2>
    <h3>2.1 Cadastro, Inscrição e Prova On-line (<code>/painel/selecao</code>)</h3>
    <ol>
      <li>Crie sua conta pessoal em <code>/cadastro</code> (ou entre em <code>/entrar</code>).</li>
      <li>No painel <code>/painel/selecao</code>, escolha a modalidade desejada:
        <ul>
          <li><strong>Minicursos:</strong> até 25 vagas por turma.</li>
          <li><strong>Cursos longos (extensivos):</strong> 10 vagas por turma, com seleção obrigatória de <strong>1ª e 2ª opção</strong> para equilibrar as alocações.</li>
          <li><strong>Reingressantes:</strong> egressos de edições anteriores informam o vínculo para classificação em fluxo próprio.</li>
        </ul>
      </li>
      <li>Inicie a <strong>prova objetiva on-line</strong> (duração de 3 horas) com salvamento contínuo das respostas e envio antes do encerramento do cronômetro.</li>
    </ol>

    <h3>2.2 Convocação e Matrícula (<code>/painel/matricula</code>)</h3>
    <p>Ao ser convocado, o candidato envia os <strong>3 documentos obrigatórios</strong> diretamente no painel (documento de identidade, comprovante de escolaridade e termo de autorização assinado à mão). Assim que a equipe aprova os documentos, o sistema converte a conta automaticamente de <strong>Público</strong> para <strong>Aluno</strong>.</p>

    <h3>2.3 Vida Acadêmica do Aluno</h3>
    <div class="two-col">
      <div class="card">
        <h3>Presença aos Sábados (<code>/painel/presenca</code>)</h3>
        <p>Durante a janela da aula, escaneie o <strong>QR Code rotativo</strong> projetado na sala (ou informe o código curto) já logado no celular. O painel exibe imediatamente o cálculo contínuo da sua frequência contra a meta mínima de <strong>75%</strong> para certificação (faltas justificadas contam positivamente na frequência).</p>
      </div>
      <div class="card">
        <h3>Notas e Materiais (<code>/painel/notas</code> e <code>/painel/materiais</code>)</h3>
        <p>Consulte suas notas por avaliação e por questão, leia gabaritos liberados pelo professor e acesse os PDFs e listas da sua turma vinculados ao repositório privado de aulas. Você também pode escolher se deseja exibir sua média no comprovante/certificado final.</p>
      </div>
    </div>

    <h2>3. Operação Diária da Equipe (<code>MEMBRO</code>)</h2>
    <h3>3.1 Revisão de Matrículas (<code>/painel/matricula</code>)</h3>
    <p>Confira os envios pendentes da edição ativa, registre aprovação ou solicitação de reenvio por documento. Cada decisão gera registro automático na trilha de auditoria.</p>

    <h3>3.2 Turmas e Chamada Rápida em 1 Minuto (<code>/painel/turmas</code> e <code>/painel/chamada</code>)</h3>
    <ul>
      <li>Abra um encontro para a data da aula e projete o <strong>QR Code rotativo</strong> na sala.</li>
      <li>Para quem estiver sem celular ou internet, toque em <strong>Presente</strong>, <strong>Falta</strong> ou <strong>Justificada</strong> na lista alfabética da turma (otimizada para celular).</li>
      <li>Ao clicar em <strong>Encerrar chamada</strong>, alunos sem registro recebem falta automaticamente e a plataforma destaca os <strong>alertas de evasão</strong> (2 faltas seguidas ou frequência abaixo de 75%).</li>
      <li><strong>Botão de 1 clique:</strong> direto do cartão de alerta de evasão, crie uma tarefa em <code>/painel/tarefas</code> para acompanhamento do estudante.</li>
    </ul>

    <h3>3.3 Lançamento de Notas e Integração Google Sheets (<code>/painel/notas</code>)</h3>
    <p>O PostgreSQL é a fonte oficial da plataforma, trabalhando em conjunto com a planilha da turma no Google Drive:</p>
    <ul>
      <li><strong>Site → Sheets (Sincronizar Drive):</strong> grava as avaliações e notas atuais na aba configurada da planilha da turma no Drive (compartilhada como Editor com a Service Account da API).</li>
      <li><strong>Sheets → Site (Importar da Planilha):</strong> quando docentes corrigirem notas direto no Sheets, clique em importar para revisar uma <strong>pré-visualização de diff</strong> das células alteradas antes de confirmar a gravação no banco.</li>
    </ul>

    <h3>3.4 Tarefas e Horas de Extensão (<code>/painel/tarefas</code>)</h3>
    <p>Gerencie demandas em modo <strong>Kanban</strong> ou <strong>Lista</strong> com categorias, prazos, prioridades, responsáveis e links para Drive/GitHub. Ao mover uma tarefa para <em>Concluído</em>, o fluxo permite registrar as <strong>horas de extensão</strong> na mesma operação (também é possível lançar horas avulsas e exportar o CSV padronizado para o CIE).</p>

    <h2>4. Coordenação, Supervisão e Auditoria (<code>SUPERVISOR</code> e <code>ADM</code>)</h2>

    <h3>4.1 Dashboard Estatístico Consolidado (<code>/painel/dashboard</code>)</h3>
    <p>Disponível em leitura para <code>SUPERVISOR</code> e <code>ADM</code>, com filtros dinâmicos por <strong>Edição</strong>, <strong>Modalidade</strong> e <strong>Turma</strong> e total anonimato dos estudantes (zero PII discente):</p>
    <table>
      <thead>
        <tr>
          <th>Painel visual dinâmico</th>
          <th>O que monitora em tempo real</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>1. Distribuição de Notas</strong></td>
          <td>Histograma nas faixas <code>0–2</code> a <code>8–10</code>, média, mediana, desvio-padrão e alerta automático de <strong>polarização em U</strong> quando ≥ 50% ficam nos extremos.</td>
        </tr>
        <tr>
          <td><strong>2. Evolução de Frequência</strong></td>
          <td>Série sábado a sábado com marcador tracejado da meta de <strong>75%</strong> e resumo por turma (aptos e alertas).</td>
        </tr>
        <tr>
          <td><strong>3. Funil e Demografia</strong></td>
          <td>Conversão de Inscritos → Convocados → Matriculados → Frequência ≥ 75%, mais distribuição por rede escolar, série e vínculo (ingressantes/reingressantes).</td>
        </tr>
        <tr>
          <td><strong>4. Horas de Extensão</strong></td>
          <td>Totais por categoria e por membro — preservando integralmente horas de ex-integrantes marcados como <code>Inativo</code>.</td>
        </tr>
        <tr>
          <td><strong>5. Série Histórica</strong></td>
          <td>Comparação lado a lado entre todas as edições (alcance, retenção, média de notas e horas acumuladas).</td>
        </tr>
      </tbody>
    </table>
    <p>O botão <strong>Exportar CSV institucional</strong> baixa o consolidado completo da edição para o relatório anual sem incluir nomes ou e-mails de alunos, registrando a exportação em <code>audit_logs</code>.</p>

    <h3>4.2 Perfis da Equipe (<code>/painel/equipe</code>) e Seleção/Contas (<code>/painel</code>)</h3>
    <ul>
      <li><strong>Aprovação da Equipe:</strong> coordenação sincroniza os envios do formulário do Drive, ajusta o texto se necessário e publica na página pública <code>/equipe</code>.</li>
      <li><strong>Gestão de Papéis (RBAC):</strong> o <code>ADM</code> promove ou altera perfis e ativa/desativa contas; a conta raiz (<code>owner</code>) tem proteção contra rebaixamento ou desativação por terceiros.</li>
    </ul>

    <h3>4.3 Trilha de Auditoria e Chaves MCP (<code>/painel/auditoria</code> e <code>/painel/chaves</code>)</h3>
    <ul>
      <li><strong>Aba Trilha de Auditoria (<code>ADM</code>):</strong> consulta paginada de todas as ações sensíveis filtráveis por canal (<code>web</code>, <code>mcp</code>, etc.) e identificador de ação, com inspeção do <code>JSON</code> de metadados.</li>
      <li><strong>Chaves de API / MCP:</strong> <code>MEMBRO</code> e <code>SUPERVISOR</code> emitem e revogam suas próprias chaves em <code>/painel/chaves</code>; o <code>ADM</code> visualiza e revoga chaves de qualquer integrante em <code>/painel/auditoria</code>. Consulte o guia <code>TUTORIAL_AGENTES_MCP.pdf</code> para configurar seu agente.</li>
    </ul>

    <div class="callout tip">
      <div class="callout-title">Checklist de segurança no uso cotidiano</div>
      <ul>
        <li>Nunca faça upload ou commit de planilhas nominais de alunos ou termos assinados nos repositórios GitHub do projeto.</li>
        <li>Desative contas de ex-integrantes em <code>/painel</code> ao fim do semestre: o acesso é bloqueado na hora sem apagar o histórico acadêmico nem as horas de extensão.</li>
        <li>Compartilhe novas planilhas de turma com a Service Account configurada no ambiente de produção antes de clicar em Sincronizar Drive.</li>
      </ul>
    </div>
    """

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <title>Manual de Uso da Plataforma Digital — Projeto Axioma</title>
  <style>{SHARED_CSS}</style>
</head>
<body>
  {body}
</body>
</html>
"""


def build_mcp_tutorial_html() -> str:
    cover = _render_cover(
        short_title="Guia de Integração axioma-mcp",
        eyebrow="Documento Oficial · Ecossistema de IA",
        title="Guia Prático de Agentes de IA (axioma-mcp)",
        subtitle=(
            "Como gerar sua chave pessoal revogável e conectar Claude Desktop, "
            "Claude Code, Antigravity ou Codex CLI à Plataforma Digital do Projeto Axioma."
        ),
        meta_items=[
            ("Servidor", "axioma-mcp (SDK mcp >= 2.0)"),
            ("Perfis habilitados", "ADM, Supervisor e Membro"),
            ("Protocolo", "stdio + HTTP REST"),
            ("Contato", "extensao@impatech.edu.br"),
        ],
    )

    claude_desktop_json = """{
  "mcpServers": {
    "axioma-mcp": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/CAMINHO/ABSOLUTO/PARA/plataforma/mcp",
        "axioma-mcp"
      ],
      "env": {
        "AXIOMA_API_URL": "https://axioma-api-gcbl.onrender.com",
        "AXIOMA_API_KEY": "axm_SUA_CHAVE_AQUI"
      }
    }
  }
}"""

    claude_code_cmd = """claude mcp add axioma-mcp \\
  -e AXIOMA_API_URL="https://axioma-api-gcbl.onrender.com" \\
  -e AXIOMA_API_KEY="axm_SUA_CHAVE_AQUI" \\
  -- uv run --directory /CAMINHO/ABSOLUTO/PARA/plataforma/mcp axioma-mcp"""

    codex_toml = """[mcp_servers.axioma_mcp]
command = "uv"
args = ["run", "--directory", "/CAMINHO/ABSOLUTO/PARA/plataforma/mcp", "axioma-mcp"]

[mcp_servers.axioma_mcp.env]
AXIOMA_API_URL = "https://axioma-api-gcbl.onrender.com"
AXIOMA_API_KEY = "axm_SUA_CHAVE_AQUI"
"""

    body = f"""
    {cover}

    <h2>1. Arquitetura e Modelo de Segurança</h2>
    <p>O servidor <code>axioma-mcp</code> foi desenhado como uma camada fina em Python sobre a mesma API REST usada pelo site. Ele <strong>nunca acessa o banco PostgreSQL diretamente</strong> e herda exatamente as permissões e bloqueios do seu usuário.</p>

    <div class="flow-strip">
      <div class="flow-box">
        <strong>1. Agente de IA</strong>
        Claude Desktop, Claude Code, Antigravity ou Codex CLI chama uma das 11 ferramentas MCP.
      </div>
      <div class="flow-arrow">→</div>
      <div class="flow-box">
        <strong>2. axioma-mcp (stdio)</strong>
        Envia requisições HTTP autenticadas com <code>Authorization: Bearer axm_...</code>.
      </div>
      <div class="flow-arrow">→</div>
      <div class="flow-box">
        <strong>3. API REST FastAPI</strong>
        Valida chave, expiração, RBAC, allowlist zero-PII e grava <code>channel="mcp"</code>.
      </div>
      <div class="flow-arrow">→</div>
      <div class="flow-box">
        <strong>4. PostgreSQL</strong>
        Retorna indicadores agregados, tarefas, horas ou alertas com IDs anônimos.
      </div>
    </div>

    <div class="callout warn">
      <div class="callout-title">Garantias obrigatórias de privacidade (Zero PII em massa)</div>
      <ul>
        <li>Rotas que expõem nomes, e-mails, notas individuais nominais ou documentos de matrícula (ex.: <code>/roster</code>, <code>/gradebook</code>, <code>/admin/selection/applications</code>, <code>/admin/audit-logs</code>, <code>/api-keys</code>) retornam <strong>403 Forbidden</strong> para qualquer chave de API, inclusive de <code>ADM</code>.</li>
        <li>Os endpoints dedicados <code>/api/v1/mcp/*</code> substituem estudantes por identificadores determinísticos anônimos (<code>ALUNO-XXXXXXXX</code>).</li>
        <li><strong>Supervisor:</strong> limitado estritamente ao escopo <code>read_only</code>. Qualquer tentativa de criar chave <code>read_write</code> ou executar escrita é bloqueada.</li>
      </ul>
    </div>

    <h2>2. Como Emitir e Revogar Chaves Pessoais</h2>
    <ol>
      <li>Acesse a plataforma autenticado com sua conta institucional:
        <ul>
          <li><strong>Membro / Supervisor:</strong> abra <code>/painel/chaves</code> (atalho no painel principal).</li>
          <li><strong>ADM:</strong> abra <code>/painel/auditoria</code> e selecione a aba <strong>Chaves de API e MCP</strong> (ou <code>/painel/chaves</code>).</li>
        </ul>
      </li>
      <li>Escolha um rótulo descritivo (ex.: <em>Antigravity Notebook Linux</em>), o escopo (<code>Somente leitura</code> ou <code>Leitura e escrita</code>) e o prazo de expiração (padrão recomendado: <strong>90 dias</strong>).</li>
      <li>Copie imediatamente o segredo exibido (prefixo <code>axm_...</code>) ou o snippet JSON pronto. <strong>A API armazena apenas o hash SHA-256</strong>: após fechar o aviso, não é possível recuperar o token completo.</li>
      <li>Para encerrar o acesso de um computador perdido ou de um ex-integrante, clique em <strong>Revogar</strong>. O bloqueio passa a valer na próxima requisição (<code>HTTP 401</code>).</li>
    </ol>

    <h2>3. Instalação Local e Configuração nos Clientes</h2>
    <p>Pré-requisitos no seu computador: Python <code>&gt;= 3.12</code> e o gerenciador <code>uv</code>. Após clonar <code>Projeto-Axioma/plataforma</code>, sincronize o ambiente do servidor MCP uma única vez:</p>
    <pre>cd /CAMINHO/ABSOLUTO/PARA/plataforma/mcp
uv sync</pre>
    <p><strong>URL da API por ambiente:</strong> use <code>http://localhost:5001</code> em desenvolvimento local com Docker/uvicorn, ou <code>https://axioma-api-gcbl.onrender.com</code> para consultar a API ao vivo.</p>

    <h3>3.1 Claude Desktop / Antigravity</h3>
    <p>Adicione o bloco abaixo no arquivo de configuração MCP do cliente (<code>claude_desktop_config.json</code> no Claude Desktop ou <code>~/.gemini/antigravity/mcp_config.json</code> no Antigravity):</p>
    <pre>{html.escape(claude_desktop_json)}</pre>

    <h3>3.2 Claude Code (CLI)</h3>
    <pre>{html.escape(claude_code_cmd)}</pre>

    <h3>3.3 OpenAI Codex CLI (<code>~/.codex/config.toml</code>)</h3>
    <pre>{html.escape(codex_toml)}</pre>

    <h2>4. Catálogo das 11 Ferramentas MCP</h2>
    <table>
      <thead>
        <tr>
          <th>Ferramenta</th>
          <th>Escopo</th>
          <th>Parâmetros principais</th>
          <th>Finalidade</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><code>quem_sou_eu</code></td>
          <td><code>read_only</code></td>
          <td>—</td>
          <td>Confirma o usuário, e-mail institucional e perfil RBAC autenticados pela chave.</td>
        </tr>
        <tr>
          <td><code>listar_edicoes_e_turmas</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>modality?</code></td>
          <td>Lista turmas, capacidades, matriculados, aulas dadas e avaliações sem PII.</td>
        </tr>
        <tr>
          <td><code>resumo_dashboard_edicao</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>modality?</code>, <code>course_id?</code></td>
          <td>Retorna os KPIs completos, os 5 painéis estatísticos e comparação entre edições.</td>
        </tr>
        <tr>
          <td><code>listar_alertas_evasao</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>course_id?</code></td>
          <td>Lista casos abaixo de 75% ou com faltas seguidas usando <code>student_ref</code> anônimo.</td>
        </tr>
        <tr>
          <td><code>resumo_frequencia_turma</code></td>
          <td><code>read_only</code></td>
          <td><code>course_id</code></td>
          <td>Série sábado a sábado da turma, taxa média e lista anonimizada de alertas.</td>
        </tr>
        <tr>
          <td><code>resumo_notas_turma</code></td>
          <td><code>read_only</code></td>
          <td><code>course_id</code></td>
          <td>Histograma 0–10, média, mediana, desvio-padrão e sinalizador <code>u_shape_alert</code>.</td>
        </tr>
        <tr>
          <td><code>listar_elegiveis_certificado</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>course_id?</code></td>
          <td>Totais por turma e listas anonimizadas de elegíveis vs. pendentes (≥ 75%).</td>
        </tr>
        <tr>
          <td><code>listar_tarefas_equipe</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>status?</code>, <code>category?</code>, <code>only_mine?</code></td>
          <td>Consulta o quadro operacional de tarefas da equipe com prazos e horas vinculadas.</td>
        </tr>
        <tr>
          <td><code>criar_ou_atualizar_tarefa</code></td>
          <td><code>read_write</code></td>
          <td><code>task_id?</code>, <code>title?</code>, <code>category?</code>, <code>status?</code>, <code>priority?</code>, <code>due_date?</code></td>
          <td>Cria nova demanda (<code>task_id</code> vazio) ou atualiza uma tarefa existente (<code>PATCH</code>).</td>
        </tr>
        <tr>
          <td><code>registrar_horas_extensao</code></td>
          <td><code>read_write</code></td>
          <td><code>category</code>, <code>hours</code>, <code>activity_date</code>, <code>notes?</code>, <code>task_id?</code></td>
          <td>Lança horas de extensão para o usuário dono da chave (<code>0.25</code> a <code>24</code> h).</td>
        </tr>
        <tr>
          <td><code>resumo_horas_extensao</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code></td>
          <td>Consolida totais acumulados de horas por integrante e categoria na edição.</td>
        </tr>
      </tbody>
    </table>

    <h2>5. Exemplos Práticos de Prompts</h2>
    <div class="card">
      <h3>Diagnóstico semanal após os sábados letivos</h3>
      <p><em>“Use o axioma-mcp para listar as turmas da edição ativa, verificar alertas de evasão e indicar quais turmas estão com histograma de notas em formato U (<code>u_shape_alert</code>). Se encontrar alertas críticos e você concordar, abra uma tarefa de acompanhamento.”</em></p>
    </div>
    <div class="card">
      <h3>Fechamento de horas para o relatório do CIE</h3>
      <p><em>“Consulte minhas tarefas pendentes com <code>listar_tarefas_equipe(only_mine=True)</code> e marque a tarefa X como concluída. Depois, registre 2,0 horas na categoria <code>aula</code> na data de sábado e me mostre o resumo atualizado de horas.”</em></p>
    </div>
    <div class="card">
      <h3>Visão consolidada para Supervisão</h3>
      <p><em>“Compare os indicadores entre as edições anteriores e a atual usando <code>resumo_dashboard_edicao</code> e destaque quantos matriculados já atingem a régua de 75% para certificação.”</em></p>
    </div>

    <h2>6. Solução de Problemas Comuns</h2>
    <table>
      <thead>
        <tr>
          <th>Sintoma / Código</th>
          <th>Causa mais provável</th>
          <th>Como resolver</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><code>HTTP 401</code> · Chave inválida ou revogada</td>
          <td>Chave revogada no painel, expirada ou com espaço extra na variável <code>AXIOMA_API_KEY</code>.</td>
          <td>Gere uma nova chave em <code>/painel/chaves</code>, atualize a configuração do cliente MCP e reinicie o agente.</td>
        </tr>
        <tr>
          <td><code>HTTP 403</code> · Escopo somente leitura</td>
          <td>Chave emitida como <code>read_only</code> ou conta com perfil <code>SUPERVISOR</code> tentando criar tarefa/hora.</td>
          <td>Use uma chave <code>read_write</code> (apenas <code>MEMBRO</code> ou <code>ADM</code>) para ações de escrita.</td>
        </tr>
        <tr>
          <td><code>HTTP 403</code> · Zero PII em massa</td>
          <td>Tentativa de chamar endpoint web restrito (ex.: roster nominal de alunos ou auditoria) via API Key.</td>
          <td>Utilize as ferramentas anônimas <code>/api/v1/mcp/*</code> no agente ou acesse diretamente pelo painel web autenticado.</td>
        </tr>
        <tr>
          <td>Erro ao iniciar comando <code>uv</code></td>
          <td>Caminho em <code>--directory</code> incorreto ou dependências ainda não instaladas em <code>mcp/</code>.</td>
          <td>Verifique o caminho absoluto da pasta <code>mcp/</code> e execute <code>cd mcp &amp;&amp; uv sync</code> manualmente no terminal.</td>
        </tr>
      </tbody>
    </table>

    <div class="callout tip">
      <div class="callout-title">Checklist antes de compartilhar ou automatizar em lote</div>
      <ul>
        <li>Jamais comite arquivos de configuração contendo sua chave <code>axm_...</code> em repositórios públicos ou privados.</li>
        <li>Para consultas e relatórios periódicos, emita uma chave dedicada com escopo <code>read_only</code>.</li>
        <li>Ao usar ferramentas de escrita, revise o resumo proposto pelo agente antes de confirmar mutações no ambiente de produção.</li>
      </ul>
    </div>
    """

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <title>Guia Prático de Agentes de IA (axioma-mcp) — Projeto Axioma</title>
  <style>{SHARED_CSS}</style>
</head>
<body>
  {body}
</body>
</html>
"""


def _compile_pdf(html_content: str, output_pdf: Path) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(html_content)
        tmp_path = Path(tmp.name)

    try:
        subprocess.run(
            ["weasyprint", str(tmp_path), str(output_pdf)],
            check=True,
        )
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> None:
    site_pdf = ROOT_DIR / "TUTORIAL_SITE.pdf"
    mcp_pdf = ROOT_DIR / "TUTORIAL_AGENTES_MCP.pdf"

    _compile_pdf(build_site_tutorial_html(), site_pdf)
    _compile_pdf(build_mcp_tutorial_html(), mcp_pdf)

    print(f"PDFs gerados:\n- {site_pdf}\n- {mcp_pdf}")


if __name__ == "__main__":
    main()
