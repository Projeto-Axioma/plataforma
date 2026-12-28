# Mapa de onde vêm os alunos

A página inicial mostra, depois de "Quem pode participar", um mapa com os bairros do Rio e os municípios de onde vêm os alunos matriculados. Ele só aparece depois que um ADM registra o início das aulas.

## No painel

Em **Painel > Turmas**, o ADM vê quantos matriculados estão no mapa, abre uma prévia e clica em **Registrar início das aulas**. A edição passa a `em_andamento`: o selo do site muda para "Ciclo 2027.1 em andamento" e o mapa entra na página inicial. **Desfazer registro** volta a edição para `planejada` e tira o mapa.

Daí em diante o mapa acompanha as matrículas, com até um minuto de atraso. Quando as aulas do ciclo seguinte começarem, ele passa a mostrar os alunos desse ciclo.

## Como um aluno entra no mapa

O formulário de inscrição pergunta o município e o bairro. `find_place` (`api/app/services/student_origins.py`) procura a resposta em `api/app/data/lugares.json` sem diferenciar acentos e maiúsculas, tolera erro de digitação e conhece alguns apelidos e favelas. No Rio, vale o bairro; fora dele, o município.

A resposta que ele não reconhece fica fora do mapa e aparece em **Painel > Turmas**, onde o ADM corrige o município ou o bairro da inscrição. "Freguesia" sem complemento cai aqui de propósito, porque há duas no Rio. Quem mora em outro estado não entra.

## O que é público

`GET /api/v1/student-origins` responde sem login. Por isso, só traz:

- nomes da lista oficial, nunca o texto que o aluno digitou;
- alunos de cada lugar em faixas (1 ou 2, 3 a 5, 6 ou mais);
- o total de cada região a partir de 3 alunos. Com 1 ou 2, o número não aparece, e a resposta não informa o total geral, que permitiria calculá-lo por subtração.

Com menos de 5 alunos no mapa, a rota responde `null` e a seção não aparece.

`GET /api/v1/admin/student-origins`, só para ADM, traz a prévia e os alunos sem lugar reconhecido.

## Contornos e lugares

```bash
node --experimental-strip-types scripts/gerar-mapa.ts
```

O script baixa os limites, simplifica o traço com o mapshaper e grava `data/mapa-rj.svg`, que o site desenha, e `api/app/data/lugares.json`, com a posição de cada lugar em quilômetros a partir do IMPA Tech. Só é preciso rodar de novo se a prefeitura criar um bairro ou se o projeto mudar de endereço. `tests/site/mapa.test.mjs` falha se o formulário sugerir um nome que não existe no mapa.

| Dado | Fonte | Licença |
|---|---|---|
| Limites dos municípios | IBGE, por `luizpedone/municipal-brazilian-geodata` | MIT, © 2017 Luiz Pedone |
| Bairros do Rio | Data.Rio, da Prefeitura, por `DATAUNIRIO/Mapas_e_Shapesfiles` | ODbL |
| Sedes dos municípios | `kelvins/municipios-brasileiros` | MIT, © Kelvin S. do Prado |

Os contornos dos bairros derivam do Data.Rio e seguem sob a ODbL, que exige o crédito: a nota embaixo do mapa precisa continuar lá.
