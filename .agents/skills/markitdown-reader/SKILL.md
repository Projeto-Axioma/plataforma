---
name: markitdown-reader
description: >-
  Use whenever reading, inspecting, or extracting content from rich or binary
  documents (.pdf, .docx, .pptx, .xlsx, .xls, .html, .epub, .zip, or web URLs)
  via the MarkItDown MCP to save tokens and receive clean Markdown. Don't use
  for plain-text source files (.ts, .tsx, .py, .json, .md, .csv) or purely
  visual layout/image inspection.
---

# Leitura Otimizada de Documentos via MarkItDown MCP

Esta skill orienta o agente a priorizar o servidor MCP **`markitdown`** (`convert_to_markdown`) ao ler documentos ricos ou binários, reduzindo drasticamente o consumo de tokens em comparação à leitura visual página por página.

## Quando usar `markitdown` (Obrigatório)

Sempre que precisar ler ou extrair texto/tabelas de:
- **PDFs** (`.pdf`) — especialmente apresentações, relatórios, editais e documentos com muitas páginas
- **Office** (`.docx`, `.pptx`, `.xlsx`, `.xls`)
- **Web / E-books** (`.html`, `.epub`, URLs `http://` ou `https://`)

### Como executar

1. Chame a ferramenta MCP `convert_to_markdown` passando a URI do arquivo:
   - Arquivo local: `file:///caminho/absoluto/para/arquivo.pdf`
   - Página web: `https://...`
2. Leia e processe o Markdown retornado diretamente no contexto.

## Quando NÃO usar `markitdown`

- **Código-fonte e texto puro** (`.ts`, `.tsx`, `.py`, `.js`, `.md`, `.txt`, `.json`, `.jsonl`, `.csv`, `.yaml`): use `read_file` diretamente (com `StartLine`/`EndLine` quando o arquivo for grande).
- **Análise estritamente visual** (verificar alinhamento de slides/UI, inspecionar gráficos sem rótulos textuais, ler imagens escaneadas sem camada de texto): use `read_file` na imagem/PDF se o Markdown vier vazio ou insuficiente.

## Fallback

Se o servidor MCP `markitdown` não estiver disponível na sessão atual, avise o usuário (ou utilize `pdftotext` / `markitdown` via terminal quando apropriado) em vez de carregar dezenas de páginas renderizadas como imagem.
