# `axioma-mcp` — Servidor MCP do Projeto Axioma

Servidor **Model Context Protocol (MCP)** baseado em `MCPServer` (SDK oficial `mcp >= 2.0`) para integrar agentes de IA (Claude Desktop, Claude Code, Antigravity e Codex CLI) à Plataforma Digital do Projeto Axioma.

## Arquitetura e Segurança

- **Acesso exclusivo via API REST (`httpx`):** o `axioma-mcp` nunca se conecta diretamente ao PostgreSQL.
- **Autenticação por chave pessoal revogável (`axm_...`):** gerada no site em `/painel/chaves` (membros e supervisores) ou `/painel/auditoria` (ADMs).
- **Zero PII em massa:** rotas de alunos nominais, notas individuais com nome, termos e administração de contas são bloqueadas para chaves de API. Relatórios de evasão e elegibilidade usam identificadores anonimizados (`ALUNO-XXXXXXXX`).
- **Auditoria automática:** todas as ações executadas com chave de API ficam gravadas em `audit_logs` com `channel = "mcp"`.

## Instalação Local

```bash
cd mcp
uv sync
```

## Execução Manual (stdio)

```bash
AXIOMA_API_URL="http://localhost:5001" \
AXIOMA_API_KEY="axm_sua_chave_aqui" \
uv run --directory /caminho/para/plataforma/mcp axioma-mcp
```

Em produção, aponte `AXIOMA_API_URL` para `https://axioma-api-gcbl.onrender.com`.

## Ferramentas Expostas (11)

1. `quem_sou_eu`
2. `listar_edicoes_e_turmas`
3. `resumo_dashboard_edicao`
4. `listar_alertas_evasao`
5. `resumo_frequencia_turma`
6. `resumo_notas_turma`
7. `listar_elegiveis_certificado`
8. `listar_tarefas_equipe`
9. `criar_ou_atualizar_tarefa`
10. `registrar_horas_extensao`
11. `resumo_horas_extensao`
