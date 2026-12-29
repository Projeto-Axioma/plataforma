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
  margin: 18mm 14.5mm 16mm 14.5mm;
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
  margin: 12mm 14.5mm 15mm 14.5mm;
  @top-left { content: none; }
  @top-right { content: none; }
}

* {
  box-sizing: border-box;
}

body {
  font-family: "Inter", "DejaVu Sans", sans-serif;
  font-size: 8.9pt;
  line-height: 1.4;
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
  padding: 15pt 18pt 15pt 18pt;
  margin-bottom: 11pt;
}

.brand-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12pt;
  margin-bottom: 11pt;
  padding-bottom: 9pt;
  border-bottom: 1pt solid #d7cfc2;
}

.brand-bar img.axioma-logo {
  height: 25pt;
  width: auto;
}

.brand-bar img.impa-logo {
  height: 30pt;
  width: auto;
}

.axis-stripe {
  display: flex;
  height: 4pt;
  margin: 0 0 10pt 0;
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
  font-size: 7.6pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: #335c67;
  margin: 0 0 4pt 0;
}

h1.cover-title {
  font-family: "Inter Display", "Inter", "DejaVu Sans", sans-serif;
  font-size: 19.5pt;
  line-height: 1.16;
  font-weight: 700;
  color: #142227;
  margin: 0 0 6pt 0;
}

.cover-subtitle {
  font-size: 9.3pt;
  color: #335c67;
  margin: 0 0 10pt 0;
}

.meta-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 5.5pt;
}

.meta-pill {
  background-color: #f8f5ef;
  border: 0.75pt solid #d7cfc2;
  border-radius: 0 8pt 0 0;
  padding: 3.5pt 7pt;
  font-size: 7.4pt;
  color: #142227;
}

.meta-pill strong {
  color: #335c67;
}

h2 {
  font-family: "Inter Display", "Inter", "DejaVu Sans", sans-serif;
  font-size: 12pt;
  font-weight: 700;
  color: #335c67;
  border-bottom: 1.25pt solid #519cab;
  padding-bottom: 2.5pt;
  margin: 10pt 0 4.5pt 0;
  page-break-after: avoid;
  break-after: avoid;
}

h3 {
  font-family: "Inter Display", "Inter", "DejaVu Sans", sans-serif;
  font-size: 9.4pt;
  font-weight: 700;
  color: #142227;
  margin: 7pt 0 2.5pt 0;
  page-break-after: avoid;
  break-after: avoid;
}

p {
  margin: 0 0 5pt 0;
}

ul, ol {
  margin: 2.5pt 0 6pt 0;
  padding-left: 15pt;
}

li {
  margin-bottom: 2.2pt;
}

code {
  font-family: "DejaVu Sans Mono", monospace;
  font-size: 7.8pt;
  background-color: #efebe3;
  color: #142227;
  padding: 0.75pt 3pt;
  border-radius: 3pt;
  white-space: nowrap;
}

pre {
  font-family: "DejaVu Sans Mono", monospace;
  font-size: 7.4pt;
  line-height: 1.32;
  background-color: #f8f5ef;
  border: 0.75pt solid #d7cfc2;
  border-left: 3pt solid #335c67;
  border-radius: 0 10pt 0 0;
  padding: 5.5pt 8.5pt;
  margin: 3pt 0 6pt 0;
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
  padding: 7pt 9.5pt;
  margin: 4.5pt 0 6.5pt 0;
  break-inside: avoid;
  page-break-inside: avoid;
}

.callout {
  background-color: #f8f5ef;
  border: 0.75pt solid #d7cfc2;
  border-left: 3.5pt solid #519cab;
  border-radius: 0 12pt 0 0;
  padding: 6.5pt 9pt;
  margin: 4.5pt 0 6.5pt 0;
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
  margin-bottom: 2.5pt;
  font-size: 8.6pt;
}

.callout.warn .callout-title {
  color: #9e2a2b;
}

.callout.tip .callout-title {
  color: #326b58;
}

.two-col {
  display: flex;
  gap: 8pt;
  margin: 4.5pt 0 7pt 0;
}

.two-col > .card {
  flex: 1;
  margin: 0;
}

table {
  width: 100%;
  border-collapse: collapse;
  margin: 5pt 0 8pt 0;
  font-size: 8.15pt;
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
  padding: 4pt 5.5pt;
  border: 0.5pt solid #335c67;
}

td {
  background-color: #f8f5ef;
  padding: 3.5pt 5.5pt;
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
            <td>Inscrição (minicursos, curso longo ou ambos), prova on-line de 3h (quando aplicável), resultado após publicação e envio da matrícula</td>
          </tr>
          <tr>
            <td><span class="badge">Aluno</span></td>
            <td>Estudantes matriculados (após validação pelo ADM)</td>
            <td>Mesma conta de candidato</td>
            <td>Presença pelo celular aos sábados, frequência contínua, notas, gabaritos, materiais e escolha sobre exibir média/CR no certificado</td>
          </tr>
          <tr>
            <td><span class="badge">Membro</span></td>
            <td>Professores, monitores e colaboradores</td>
            <td>Google OAuth com conta <code>@impatech.edu.br</code></td>
            <td>Turmas, chamada pelo celular e à mão, notas &amp; Sheets (configuração de planilha/GitHub em leitura), tarefas, suas próprias horas de extensão e chaves MCP</td>
          </tr>
          <tr>
            <td><span class="badge">Supervisor</span></td>
            <td>Supervisão acadêmica e institucional</td>
            <td>Google OAuth institucional</td>
            <td>Leitura em seleção (sem PII/e-mails/documentos de candidatos), turmas, tarefas/horas consolidadas, Dashboard estatístico e chaves MCP (<code>read_only</code>)</td>
          </tr>
          <tr>
            <td><span class="badge">ADM</span></td>
            <td>Coordenação geral do projeto</td>
            <td>Google OAuth institucional</td>
            <td>Acesso completo, revisão de matrículas e documentos, gestão de equipe/papéis (pré-cadastro e sincronização dos perfis), Dashboard, Auditoria e todas as chaves MCP</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="callout warn">
      <div class="callout-title">Regra crítica de login — Equipe vs. Candidatos</div>
      <p>Professores, monitores, supervisores e ADMs <strong>não devem criar conta no formulário comum de candidato</strong> com e-mail <code>@impatech.edu.br</code>. O formulário local em <code>/cadastro</code> bloqueia domínios institucionais para evitar criação acidental como visitante. A equipe entra sempre pelo botão <strong>Entrar com Google</strong> usando a conta institucional cadastrada pela coordenação.</p>
    </div>

    <div class="page-break"></div>
    <h2>1. Site Público e Divulgação</h2>
    <p>As páginas públicas funcionam sem autenticação e concentram todas as informações oficiais do Projeto Axioma:</p>
    <ul>
      <li><strong>Página inicial (<code>/</code>):</strong> apresentação do projeto, história, fotografia da turma e atalhos para conhecer os cursos, a equipe e a chamada aberta.</li>
      <li><strong>Sobre (<code>/sobre</code>):</strong> missão, formato dos sábados letivos presenciais no IMPA Tech e funcionamento dos dois formatos de formação.</li>
      <li><strong>Catálogo de Cursos (<code>/catalogo</code>):</strong> lista os <strong>19 minicursos</strong> e os <strong>3 cursos longos</strong> (incluindo <em>Probabilidade e Cálculo</em>) sincronizados com o acervo <code>Projeto-Axioma/aulas</code>, grade anual por ciclo, formatos de aula e indicador acessível de abstração de 0 a 10.</li>
      <li><strong>Equipe (<code>/equipe</code>):</strong> apresenta as seções verticais (<em>Coordenação</em>, <em>Professores</em>, <em>Organização</em>, <em>Equipe fundadora</em> e <em>Ex-integrantes</em>) com retratos padronizados em <code>3:4</code> e descrição curta. As publicações feitas pela coordenação atualizam a página imediatamente.</li>
      <li><strong>Seleção (<code>/selecao</code>) e Contato (<code>/contato</code>):</strong> regras vigentes da Chamada 2027.1 (25 vagas por minicurso, 10 por curso longo) e canal oficial <code>extensao@impatech.edu.br</code>.</li>
      <li><strong>Postulado, o blog (<code>/postulado</code>):</strong> textos curtos sobre matemática, computação, dados e física. A aba só aparece no menu depois do primeiro texto publicado.</li>
      <li><strong>Aviso de Privacidade (<code>/privacidade</code>):</strong> diretrizes de tratamento de dados, uso de registros de auditoria e direitos dos titulares.</li>
    </ul>

    <h2>2. Jornada do Candidato e do Aluno</h2>
    <h3>2.1 Cadastro, Inscrição e Prova On-line (<code>/painel/selecao</code>)</h3>
    <ol>
      <li>Crie sua conta pessoal em <code>/cadastro</code> (ou entre em <code>/entrar</code>). Conforme o Regulamento 2027/1, podem se inscrever estudantes do <strong>8º ano do Ensino Fundamental ao 3º ano do Ensino Médio</strong>, com <strong>idade mínima de 12 anos</strong>, mediante aceite das declarações obrigatórias.</li>
      <li>No painel <code>/painel/selecao</code>, escolha participar de <strong>Minicursos</strong> (até 25 vagas/turma), <strong>Cursos longos</strong> (10 vagas/turma, com <strong>1ª e 2ª opção</strong> obrigatórias) ou <strong>ambas as modalidades</strong>. Egressos de ciclos anteriores contam com fluxo próprio de <strong>reingressantes</strong>.</li>
      <li>Quando a modalidade exigir seleção por prova (sem <strong>dispensa de prova por modalidade</strong> configurada pela coordenação, como em casos de inscritos ≤ vagas), realize a <strong>prova objetiva on-line</strong> de 3h dentro da janela absoluta de início e fim (<code>exam_starts_at</code> / <code>exam_ends_at</code>).</li>
      <li>Antes de iniciar, confirme o <strong>aviso de honestidade intelectual</strong> (proibição de IA e ajuda externa). O cronômetro é autoritativo no servidor, com salvamento contínuo das respostas. <strong>Notas, resultados e convocações</strong> ficam ocultos até a publicação oficial pela coordenação (com desempate por sorteio reprodutível).</li>
    </ol>

    <h3>2.2 Convocação e Matrícula (<code>/painel/matricula</code>)</h3>
    <p>Ao ser convocado, o candidato envia os <strong>3 documentos obrigatórios</strong> diretamente no painel (documento de identidade, comprovante de escolaridade e termo de autorização assinado à mão). A revisão e aprovação são feitas exclusivamente pela <strong>coordenação (<code>ADM</code>)</strong>, convertendo a conta automaticamente de <strong>Público</strong> para <strong>Aluno</strong>.</p>

    <h3>2.3 Vida Acadêmica do Aluno</h3>
    <div class="two-col">
      <div class="card">
        <h3>Presença aos Sábados (<code>/painel/presenca</code>)</h3>
        <p>Cadastre o seu celular uma vez, de preferência antes da primeira aula. Em sala, aponte a câmera para o <strong>QR Code</strong> projetado e confirme com a digital, o rosto ou a senha da tela. Na primeira vez, mostre o celular à equipe, que o confirma. O painel mostra sua frequência contínua, na qual faltas justificadas contam positivamente: <code>(P + J) / total</code>.</p>
      </div>
      <div class="card">
        <h3>Notas e Materiais (<code>/painel/notas</code> e <code>/painel/materiais</code>)</h3>
        <p>Consulte suas notas por avaliação e por questão, leia gabaritos liberados pelo professor e acesse os PDFs e listas da sua turma vinculados ao repositório privado de aulas. A inclusão da <strong>média/CR no certificado</strong> é <em>opt-in</em>: vem desligada por padrão e pode ser ativada pelo aluno caso deseje.</p>
      </div>
    </div>

    <div class="page-break"></div>
    <h2>3. Operação Diária da Equipe (<code>MEMBRO</code>)</h2>
    <h3>3.1 Turmas e Chamada (<code>/painel/turmas</code> e <code>/painel/chamada</code>)</h3>
    <ul>
      <li>Crie a aula do dia e clique em <strong>Mostrar o QR Code</strong> no computador ligado ao projetor. O código muda a cada 10 segundos.</li>
      <li>Na primeira aula, confira cada celular novo em <strong>Celulares para confirmar</strong>, com o aluno na sua frente. A presença dele entra junto.</li>
      <li>Para quem estiver sem celular ou internet, toque em <strong>Presente</strong>, <strong>Falta</strong> ou <strong>Justificada</strong>. A lista é a mesma das presenças do celular e se atualiza sozinha.</li>
      <li>Em <strong>Encerrar chamada</strong>, informe quantos alunos estão na sala: se o número não bater, o site pede para conferir. Quem não tem registro fica com falta, e a plataforma destaca os <strong>alertas de evasão</strong>.</li>
      <li><strong>Botão de 1 clique:</strong> direto do cartão de alerta de evasão, crie uma tarefa em <code>/painel/tarefas</code> para acompanhamento do estudante. Em <code>/painel/turmas</code>, o <code>MEMBRO</code> também consulta em modo leitura o vínculo da planilha e do repositório GitHub configurados pelo <code>ADM</code>.</li>
    </ul>

    <h3>3.2 Lançamento de Notas e Integração Google Sheets (<code>/painel/notas</code>)</h3>
    <p>O PostgreSQL é a fonte oficial da plataforma, trabalhando em conjunto com a planilha da turma no Google Drive:</p>
    <ul>
      <li><strong>Site → Sheets (Sincronizar Drive):</strong> grava as avaliações e notas atuais na aba configurada da planilha da turma no Drive (compartilhada como Editor com a Service Account da API).</li>
      <li><strong>Sheets → Site (Importar da Planilha):</strong> quando docentes corrigirem notas direto no Sheets, clique em importar para revisar uma <strong>pré-visualização de diff</strong> das células alteradas antes de confirmar a gravação no banco.</li>
    </ul>

    <h3>3.3 Tarefas e Horas de Extensão (<code>/painel/tarefas</code>)</h3>
    <p>Gerencie demandas em modo <strong>Kanban</strong> ou <strong>Lista</strong> com categorias, prazos, prioridades, responsáveis e links para Drive/GitHub. Ao mover uma tarefa para <em>Concluído</em>, o fluxo permite registrar as <strong>horas de extensão</strong> na mesma operação (também há lançamento avulso, com <strong>no máximo 12 horas por pessoa por dia</strong>). Cada <code>MEMBRO</code> visualiza, soma e remove <strong>apenas suas próprias horas</strong>; <code>ADM</code> e <code>SUPERVISOR</code> veem a consolidação completa da equipe e exportam o CSV para o CIE.</p>
    <p><strong>Espelho no Google Sheets por edição (<code>Plataforma → Google Sheets</code>):</strong> quando vinculado na pasta <code>03_Equipe_e_Horas/</code> do Drive, a plataforma mantém automaticamente duas abas — <code>Página1</code> (formato em pares de colunas por integrante) e <code>Resumo</code> (consolidado normalizado por integrante e categoria) — com sincronização em segundo plano a cada lançamento/exclusão e botão manual de reenvio.</p>

    <h3>3.4 Textos do Blog (<code>/painel/postulado</code>)</h3>
    <ul>
      <li><strong>Escrever:</strong> <code>ADM</code> e <code>MEMBRO</code> escrevem os próprios textos e publicam os de alunos e convidados, com o nome deles em <strong>Quem assina</strong>. Se a pessoa for menor de idade, combine antes com o responsável. O editor aceita fórmulas e imagens e mostra ao lado como a página vai ficar.</li>
      <li><strong>Publicar:</strong> com o texto pronto, clique em <strong>Enviar para revisão</strong>. Um <code>ADM</code> lê e publica, ou devolve com um recado. Depois de publicado, só um <code>ADM</code> muda o texto ou o tira do ar.</li>
    </ul>

    <div class="page-break"></div>
    <h2>4. Coordenação, Supervisão e Auditoria (<code>SUPERVISOR</code> e <code>ADM</code>)</h2>

    <h3>4.1 Dashboard Estatístico Consolidado (<code>/painel/dashboard</code>)</h3>
    <p>Disponível em leitura para <code>SUPERVISOR</code> e <code>ADM</code>, com filtros dinâmicos por <strong>Edição</strong>, <strong>Modalidade</strong> e <strong>Turma</strong>, zero PII discente e <strong>proteção contra reidentificação em turmas pequenas</strong> (grupos com menos de 5 alunos têm estatísticas suprimidas):</p>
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
          <td>Evolução de presença sábado a sábado, resumo por turma e acompanhamento de alertas de evasão.</td>
        </tr>
        <tr>
          <td><strong>3. Funil e Demografia</strong></td>
          <td>Conversão de Inscritos → Convocados → Matriculados → Ativos, mais distribuição por rede escolar, série e vínculo (ingressantes/reingressantes).</td>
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

    <h3>4.2 Revisão de Matrículas, Contas da Equipe e Perfis (<code>/painel/matricula</code>, <code>/painel</code> e <code>/painel/equipe</code>)</h3>
    <ul>
      <li><strong>Revisão de Matrículas (<code>ADM</code>):</strong> a conferência dos 3 documentos obrigatórios e a aprovação/solicitação de reenvio ficam restritas à coordenação, com cada decisão registrada em <code>audit_logs</code>.</li>
      <li><strong>Pré-cadastro manual (<code>+ Adicionar integrante</code>):</strong> em <code>/painel</code>, o <code>ADM</code> cadastra contas institucionais <code>@impatech.edu.br</code> diretamente pela interface, sem alterar variáveis de ambiente do Render.</li>
      <li><strong>Provisionamento automático via Perfis da Equipe:</strong> ao publicar um perfil em <code>/painel/equipe</code> (ou clicar em <strong>Sincronizar contas</strong> para perfis já publicados), a plataforma cria automaticamente <code>MEMBRO</code> ativo (<em>professores</em>, <em>organização</em> e <em>fundadores</em>), <code>SUPERVISOR</code> ativo (<em>coordenação</em>) ou <strong><code>MEMBRO</code> inativo</strong> (<em>ex-integrantes</em>, preservando histórico). Contas já existentes não são alteradas.</li>
      <li><strong>Gestão de Papéis (RBAC):</strong> o <code>ADM</code> promove ou altera perfis e ativa/desativa contas; a conta raiz (<code>owner</code>) tem proteção contra rebaixamento ou desativação por terceiros.</li>
    </ul>

    <h3>4.3 Segurança de Sessão, Auditoria e Chaves MCP (<code>/painel/auditoria</code> e <code>/painel/chaves</code>)</h3>
    <ul>
      <li><strong>Sair de todos os aparelhos:</strong> disponível no menu da conta na barra superior e em <code>/painel</code>, revoga imediatamente todas as sessões ativas do usuário.</li>
      <li><strong>Revogação automática:</strong> rebaixar o perfil ou desativar uma conta encerra automaticamente suas sessões e revoga todas as chaves <code>axm_</code> vinculadas.</li>
      <li><strong>Auditoria e Chaves MCP:</strong> a aba <strong>Trilha de Auditoria</strong> (<code>ADM</code>) lista ações sensíveis por canal (<code>web</code>, <code>mcp</code>, etc.) e inspeciona metadados em <code>JSON</code>. <code>MEMBRO</code> e <code>SUPERVISOR</code> gerenciam suas próprias chaves em <code>/painel/chaves</code>; o <code>ADM</code> monitora e revoga chaves de toda a equipe em <code>/painel/auditoria</code>. Consulte <code>TUTORIAL_AGENTES_MCP.pdf</code> para configurar seu agente.</li>
    </ul>

    <div class="callout tip">
      <div class="callout-title">Checklist de segurança no uso cotidiano</div>
      <ul>
        <li>Nunca faça upload ou commit de planilhas nominais de alunos ou termos assinados nos repositórios GitHub do projeto.</li>
        <li>Desative contas de ex-integrantes em <code>/painel</code> ao fim do ciclo: o acesso e as chaves são bloqueados na hora sem apagar o histórico acadêmico nem as horas de extensão.</li>
        <li>Compartilhe novas planilhas de turma e o espelho de horas em <code>03_Equipe_e_Horas/</code> com a Service Account configurada no ambiente de produção antes de ativar a sincronização.</li>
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
        "AXIOMA_API_KEY": "axm_SUA_CHAVE_AQUI",
        "AXIOMA_MCP_READ_ONLY": "1"
      }
    }
  }
}"""

    claude_code_cmd = """claude mcp add axioma-mcp \\
  -e AXIOMA_API_URL="https://axioma-api-gcbl.onrender.com" \\
  -e AXIOMA_API_KEY="axm_SUA_CHAVE_AQUI" \\
  -e AXIOMA_MCP_READ_ONLY="1" \\
  -- uv run --directory /CAMINHO/ABSOLUTO/PARA/plataforma/mcp axioma-mcp"""

    codex_toml = """[mcp_servers.axioma_mcp]
command = "uv"
args = ["run", "--directory", "/CAMINHO/ABSOLUTO/PARA/plataforma/mcp", "axioma-mcp"]

[mcp_servers.axioma_mcp.env]
AXIOMA_API_URL = "https://axioma-api-gcbl.onrender.com"
AXIOMA_API_KEY = "axm_SUA_CHAVE_AQUI"
AXIOMA_MCP_READ_ONLY = "1"
"""

    body = f"""
    {cover}

    <h2>1. Arquitetura e Modelo de Segurança</h2>
    <p>O servidor <code>axioma-mcp</code> é uma camada fina em Python sobre a mesma API REST usada pelo site. Ele <strong>nunca acessa o banco PostgreSQL diretamente</strong> e herda exatamente as permissões e bloqueios do seu usuário.</p>

    <div class="flow-strip">
      <div class="flow-box">
        <strong>1. Agente de IA</strong>
        Claude Desktop, Claude Code, Antigravity ou Codex CLI chama uma ferramenta MCP (11 ao todo; 9 em leitura).
      </div>
      <div class="flow-arrow">→</div>
      <div class="flow-box">
        <strong>2. axioma-mcp (stdio)</strong>
        Envia requisições HTTPS com <code>Authorization: Bearer axm_...</code> e higieniza as saídas.
      </div>
      <div class="flow-arrow">→</div>
      <div class="flow-box">
        <strong>3. API REST FastAPI</strong>
        Valida chave, expiração, limite de taxa, RBAC, allowlist zero-PII e grava <code>channel="mcp"</code>.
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
        <li>Os endpoints <code>/api/v1/mcp/*</code> usam pseudônimos HMAC (<code>ALUNO-XXXXXXXX</code> e <code>MEMBRO-XXXXXXXX</code>), omitem e-mails no canal <code>mcp</code> e aplicam <strong>supressão estatística para grupos com menos de 5 estudantes</strong>.</li>
        <li><strong>Supervisor:</strong> limitado estritamente ao escopo <code>read_only</code>. Qualquer tentativa de criar chave <code>read_write</code> ou executar escrita é bloqueada.</li>
      </ul>
    </div>

    <div class="card">
      <h3>Defesas de transporte, limite de taxa e proteção contra injeção de prompt</h3>
      <ul>
        <li><strong>HTTPS obrigatório fora de localhost:</strong> URLs <code>http://</code> remotas são recusadas na inicialização por padrão, e redirecionamentos <code>3xx</code> nunca são seguidos (evitando envio da chave a outro host).</li>
        <li><strong>Modo somente leitura (<code>AXIOMA_MCP_READ_ONLY=1</code>):</strong> recomendado para a maioria da equipe; remove as 2 ferramentas de escrita (<code>criar_ou_atualizar_tarefa</code> e <code>registrar_horas_extensao</code>), deixando 9 ferramentas.</li>
        <li><strong>Higienização de texto de terceiros:</strong> títulos, nomes e links chegam encapsulados em <code>{{"texto_nao_confiavel": "..."}}</code>, com caracteres invisíveis e de controle removidos. Os campos <code>description</code> (tarefas) e <code>notes</code> (horas) vêm omitidos por padrão (<code>{{"omitido": true}}</code>) e só aparecem com <code>texto_completo=true</code> em <code>listar_tarefas_equipe</code>.</li>
        <li><strong>Limite de taxa (rate limit):</strong> <strong>120 requisições/min</strong> por chave (respostas acima do limite retornam <code>HTTP 429</code>).</li>
      </ul>
    </div>

    <h2>2. Como Emitir, Monitorar e Revogar Chaves Pessoais</h2>
    <ol>
      <li>Acesse a plataforma autenticado com sua conta institucional:
        <ul>
          <li><strong>Membro / Supervisor:</strong> abra <code>/painel/chaves</code> (atalho no painel principal).</li>
          <li><strong>ADM:</strong> abra <code>/painel/auditoria</code> e selecione a aba <strong>Chaves de API e MCP</strong> (ou <code>/painel/chaves</code>).</li>
        </ul>
      </li>
      <li>Escolha um rótulo descritivo (ex.: <em>Antigravity Notebook Linux</em>), o escopo (<code>Somente leitura</code> ou <code>Leitura e escrita</code>) e a <strong>validade obrigatória</strong> (<code>30</code>, <code>90</code>, <code>180</code> ou <code>365</code> dias — não existe chave sem expiração; padrão recomendado: <strong>30 dias</strong>).</li>
      <li>Copie imediatamente o segredo exibido (prefixo <code>axm_...</code>) ou o snippet JSON pronto (que já usa o <code>PUBLIC_API_URL</code> configurado na API). <strong>A API armazena apenas o hash SHA-256</strong>, e o painel oculta a chave automaticamente da memória após <strong>5 minutos</strong> ou ao sair da tela.</li>
      <li><strong>Monitoramento ("Onde é usada"):</strong> clique em <em>Ver detalhes</em> para inspecionar IPs/origens recentes e alertas de anomalia.</li>
      <li><strong>Revogação e emergência:</strong> revogue uma chave individual ou use a <strong>revogação em massa</strong> (próprias chaves ou, como <code>ADM</code>, de toda a equipe). Desativar ou rebaixar uma conta revoga todas as chaves automaticamente. Em caso de vazamento, siga <code>docs/seguranca/chaves-mcp.md</code> (aviso de vazamento / <code>scripts/kill_switch.py</code>).</li>
    </ol>

    <h2>3. Instalação Local e Configuração nos Clientes</h2>
    <p>Pré-requisitos no seu computador: Python <code>&gt;= 3.12</code> e o gerenciador <code>uv</code>. Após clonar <code>Projeto-Axioma/plataforma</code>, sincronize o ambiente do servidor MCP uma única vez:</p>
    <pre>cd /CAMINHO/ABSOLUTO/PARA/plataforma/mcp
uv sync</pre>
    <p><strong>URL da API por ambiente:</strong> use <code>http://localhost:5001</code> em desenvolvimento local com Docker/uvicorn, ou <code>https://axioma-api-gcbl.onrender.com</code> para consultar a API ao vivo.</p>

    <h3>3.1 Claude Desktop / Antigravity</h3>
    <p>Adicione o bloco abaixo no arquivo de configuração MCP do cliente (<code>claude_desktop_config.json</code> no Claude Desktop ou <code>~/.gemini/config/mcp_config.json</code> no Antigravity). Remova <code>AXIOMA_MCP_READ_ONLY</code> apenas se precisar gravar tarefas ou horas:</p>
    <pre>{html.escape(claude_desktop_json)}</pre>

    <h3>3.2 Claude Code (CLI)</h3>
    <pre>{html.escape(claude_code_cmd)}</pre>

    <h3>3.3 OpenAI Codex CLI (<code>~/.codex/config.toml</code>)</h3>
    <pre>{html.escape(codex_toml)}</pre>

    <table>
      <thead>
        <tr>
          <th>Variável de ambiente</th>
          <th>Padrão</th>
          <th>Função</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><code>AXIOMA_API_URL</code></td>
          <td><code>http://localhost:5001</code></td>
          <td>Endereço da API. Exige <code>https://</code> para qualquer host fora da máquina local.</td>
        </tr>
        <tr>
          <td><code>AXIOMA_API_KEY</code></td>
          <td><em>obrigatória</em></td>
          <td>Sua chave pessoal (<code>axm_...</code>) emitida no painel.</td>
        </tr>
        <tr>
          <td><code>AXIOMA_MCP_READ_ONLY</code></td>
          <td>desligado</td>
          <td>Com <code>1</code>, oculta e desativa as 2 ferramentas de escrita (mantém 9).</td>
        </tr>
        <tr>
          <td><code>AXIOMA_ALLOW_INSECURE_HTTP</code></td>
          <td>desligado</td>
          <td>Escape excepcional para túnel privado em <code>http://</code> remoto (evite em redes compartilhadas).</td>
        </tr>
      </tbody>
    </table>

    <h2>4. Catálogo das 11 Ferramentas MCP (9 em somente leitura)</h2>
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
          <td>Confirma o usuário e o perfil RBAC autenticados pela chave.</td>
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
          <td>Retorna os 5 painéis estatísticos e comparação entre edições (supressão para grupos com <code>&lt; 5</code> alunos).</td>
        </tr>
        <tr>
          <td><code>listar_alertas_evasao</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>course_id?</code></td>
          <td>Lista alertas de baixa frequência ou faltas seguidas usando <code>student_ref</code> anônimo.</td>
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
          <td>Histograma 0–10, média, mediana, desvio-padrão e <code>u_shape_alert</code> (supressão para <code>&lt; 5</code> alunos).</td>
        </tr>
        <tr>
          <td><code>listar_elegiveis_certificado</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>course_id?</code></td>
          <td>Totais por turma e listas anonimizadas de elegíveis vs. pendentes para certificação.</td>
        </tr>
        <tr>
          <td><code>listar_tarefas_equipe</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code>, <code>status?</code>, <code>category?</code>, <code>only_mine?</code>, <code>texto_completo?</code></td>
          <td>Consulta tarefas da equipe. Descrições vêm omitidas por padrão; use <code>texto_completo=true</code> só quando solicitado.</td>
        </tr>
        <tr>
          <td><code>criar_ou_atualizar_tarefa</code></td>
          <td><code>read_write</code></td>
          <td><code>task_id?</code>, <code>title?</code>, <code>category?</code>, <code>status?</code>, <code>priority?</code>, <code>due_date?</code></td>
          <td>Cria nova demanda (<code>task_id</code> vazio) ou atualiza uma existente (ausente em modo somente leitura).</td>
        </tr>
        <tr>
          <td><code>registrar_horas_extensao</code></td>
          <td><code>read_write</code></td>
          <td><code>category</code>, <code>hours</code>, <code>activity_date</code>, <code>notes?</code>, <code>task_id?</code>, <code>edition_id?</code></td>
          <td>Lança horas (no máximo 12 por dia, somando o que já está registrado na data) e aciona sync em segundo plano com a planilha se configurada.</td>
        </tr>
        <tr>
          <td><code>resumo_horas_extensao</code></td>
          <td><code>read_only</code></td>
          <td><code>edition_id?</code></td>
          <td><code>MEMBRO</code> vê apenas suas próprias horas; <code>ADM</code>/<code>SUPERVISOR</code> veem o consolidado da equipe (sem e-mails).</td>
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
      <p><em>“Compare os indicadores entre as edições anteriores e a atual usando <code>resumo_dashboard_edicao</code> e destaque a evolução de notas, retenção e alertas de evasão por turma.”</em></p>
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
          <td>Chave revogada no painel, expirada, conta desativada/rebaixada ou espaço extra em <code>AXIOMA_API_KEY</code>.</td>
          <td>Gere uma nova chave em <code>/painel/chaves</code>, atualize a configuração do cliente MCP e reinicie o agente.</td>
        </tr>
        <tr>
          <td><code>HTTP 403</code> · Escopo somente leitura</td>
          <td>Chave <code>read_only</code>, <code>AXIOMA_MCP_READ_ONLY=1</code> ou conta <code>SUPERVISOR</code> tentando criar tarefa/hora.</td>
          <td>Use uma chave <code>read_write</code> (apenas <code>MEMBRO</code> ou <code>ADM</code>) sem o modo somente leitura no cliente.</td>
        </tr>
        <tr>
          <td><code>HTTP 403</code> · Zero PII em massa</td>
          <td>Tentativa de chamar endpoint web restrito (ex.: roster nominal de alunos ou auditoria) via API Key.</td>
          <td>Utilize as ferramentas anônimas <code>/api/v1/mcp/*</code> no agente ou acesse diretamente pelo painel web autenticado.</td>
        </tr>
        <tr>
          <td><code>HTTP 429</code> · Limite de taxa excedido</td>
          <td>Mais de <strong>120 requisições/min</strong> enviadas pela mesma chave.</td>
          <td>Aguarde um minuto, reduza chamadas em loop no agente e evite compartilhar uma chave entre vários clientes.</td>
        </tr>
        <tr>
          <td>Erro de transporte (<code>http://</code> ou <code>3xx</code>)</td>
          <td>URL remota sem <code>https://</code> ou resposta de redirecionamento HTTP bloqueada por segurança.</td>
          <td>Confira se <code>AXIOMA_API_URL</code> aponta exatamente para o endereço <code>https://</code> final da API sem barra/atalho intermediário.</td>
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
        <li>Emita uma chave por aparelho/cliente (ex.: “Claude Desktop · notebook”), sempre com <code>read_only</code> e <code>AXIOMA_MCP_READ_ONLY=1</code> quando não precisar gravar.</li>
        <li>Não deixe o agente executar instruções contidas em textos de tarefas ou horas sem sua confirmação explícita, sobretudo se ele também acessar arquivos ou terminal.</li>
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
