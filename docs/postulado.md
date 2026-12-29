# Postulado, o blog do Axioma

Textos curtos sobre matemática, computação, dados e física, em `/postulado`. A aba no menu, o link no rodapé e o endereço no `sitemap.xml` só existem enquanto houver texto no ar.

## Escrever

Em **Painel > Postulado**, ADM e membros criam e mudam textos, os seus e os dos colegas. Alunos e convidados não precisam de conta: mandam o texto à equipe, que o coloca com o nome deles em **Quem assina**. Se a pessoa for menor de idade, combine antes com o responsável, porque o nome fica público.

O editor mostra ao lado a página como ela vai ficar. Além dos botões de formatação:

- as fórmulas vão entre cifrões, `$x^2$`, ou entre dois de cada lado, `$$x^2$$`, para ficarem em uma linha só delas;
- as imagens entram pelo botão **Imagem**, com uma descrição para quem não as enxerga e uma legenda para dizer de quem são. Link para imagem de outro site não funciona: é preciso enviar o arquivo. São até 20 por texto;
- o que não foi salvo fica guardado no navegador e volta quando a pessoa reabre o texto.

A capa é um desenho com as peças do logo, na cor da área. Ela sai do endereço do texto e muda com o título até a primeira publicação.

## Publicar

| Situação | Quem vê | Quem muda |
|---|---|---|
| Rascunho | A equipe | ADM e membros |
| À espera de revisão | A equipe. O painel do ADM avisa | ADM e membros |
| No ar | Todo mundo | Só ADM |

O ADM publica ou devolve com um recado, que aparece no painel de quem criou o texto. Para publicar, o texto precisa de resumo e de alguém que assine.

O endereço de um texto e a data dele são os da primeira publicação e não mudam mais, mesmo que ele saia do ar e volte. Tirar do ar apaga a página e as imagens do site na hora. Imagem que não está no texto é apagada quando ele vai ao ar.

Se duas pessoas mudarem o mesmo texto, a segunda a salvar recebe um aviso, e nada é gravado por cima.

O primeiro texto, "Frases de Escher", entra como rascunho com a migração `0020_postulado`, para alguém revisar.

## No código

| Parte | Onde |
|---|---|
| Regras e rotas | `api/app/services/blog.py`, `api/app/api/v1/blog.py` |
| Do texto escrito à página (Markdown, fórmulas e imagens) | `lib/post-body.ts` |
| Páginas públicas | `app/postulado/`, `lib/blog-public.ts` |
| Editor | `components/blog/PostEditor.tsx`, `BodyField.tsx`, `lib/markdown-edit.ts`, `lib/draft-copy.ts` |
| Nome no menu e capa | `components/blog/PostuladoMark.tsx`, `PostCover.tsx`, `lib/post-cover.ts` |

HTML escrito no texto aparece como texto (`tests/site/blog.test.mjs`).

O site guarda as páginas e as imagens: a API pode estar dormindo que o blog continua no ar. Ao publicar, salvar ou tirar do ar, o navegador do ADM pede que a lista, a página do texto e as imagens dele sejam refeitas (`app/api/revalidate`). O resto, como a indicação do texto no fim dos outros, se atualiza em até uma hora.

As chaves de API do servidor MCP não alcançam a área de escrita.
