# Atividades online e fórum de dúvidas

Os dois ficam na área logada, fechados para a turma e a equipe, e aceitam fórmulas entre cifrões, como `$x^2$`.

## Atividades online

Em **Painel > Atividades**, quem dá aula escreve listas, testes e provas que a turma responde pelo site. Usar é opcional: quem aplica em papel continua lançando as notas em **Notas**, e nada muda.

### Como a atividade vira nota

Ao criar, o professor escolhe uma destas formas:

| Escolha | Pontos do aluno | Planilha de notas |
|---|---|---|
| Vale nota pelos acertos | O site corrige múltipla escolha e resposta numérica; a questão aberta espera o professor | A nota entra sozinha |
| Vale nota por responder | Quem responde ganha os pontos da questão, certa ou errada | A nota entra sozinha |
| Não vale nota | O aluno só vê a correção | Não entra |

Ao publicar uma atividade que vale nota, o site cria a coluna dela na planilha da turma, com o título, o peso e a nota máxima das regras. O professor também pode apontar uma coluna vazia que já exista. Daí em diante:

- a nota é a fração dos pontos que o aluno fez, na escala da nota máxima. Com mais de uma tentativa, vale a melhor;
- mudar o gabarito, os pontos, o peso ou o prazo refaz as notas, e anular uma questão dá os pontos dela a todos;
- **nota mudada à mão, em Notas ou na planilha do Google, não é mais trocada pelo site.** Em "Respostas da turma" dá para voltar à do site;
- depois do prazo, quem não entregou fica sem nota ou com zero, conforme as regras.

O título, o peso, a nota máxima e o prazo dessa coluna só mudam pela atividade.

### Entrega

As respostas são salvas enquanto o aluno escreve. Sem conexão, a página avisa e tenta de novo até conseguir. Quando o tempo de prova ou o prazo acaba, o site entrega o que estiver salvo, mesmo com a página fechada: a entrega é registrada quando alguém abre a atividade, as notas ou o painel. O login de quem está em uma prova com tempo marcado vale até o fim dela; na atividade sem tempo, os 60 minutos recomeçam a cada resposta salva. A prova do processo seletivo segue as mesmas regras: usa a mesma fila de respostas e o mesmo login.

As respostas certas e a resolução só aparecem quando o aluno não tem mais tentativa. A nota ainda não liberada fica fora do boletim e da média que ele vê.

Depois que alguém começa a responder, as questões não entram, não saem e não mudam de ordem, e a atividade não pode ser apagada.

## Fórum de dúvidas

Em **Painel > Dúvidas**, cada turma tem o seu. O aluno pergunta, qualquer um da turma responde, e quem perguntou (ou a equipe) marca a resposta que resolveu. A supervisão lê, mas não escreve.

Como há menores de idade:

- o nome completo de quem escreve aparece para a turma, e não há mensagem anônima nem privada;
- ninguém edita o que publicou, para a equipe ver o que foi escrito. O aluno pode apagar as próprias respostas, e a própria pergunta enquanto ela não tem resposta;
- o aluno pode avisar a equipe sobre uma mensagem. O aviso só aparece para ADM e membros e continua lá mesmo que o autor apague a mensagem;
- ADM e membros removem e restauram qualquer mensagem. A removida some para os alunos, mas o texto fica guardado;
- são no máximo 12 mensagens por conta em 10 minutos.

## Avisos

A plataforma não manda e-mail. O início do painel diz à turma quantas perguntas estão sem resposta, a quem perguntou que chegou resposta, ao aluno o que falta entregar e à equipe o que falta corrigir ou conferir.

## No código

| Parte | API (`api/app/`) | Site |
|---|---|---|
| Atividades | `services/activities.py` (correção e notas), `api/v1/activities.py` (equipe), `api/v1/student_activities.py` (aluno) | `components/activities/`, `lib/activities.ts`, `lib/answer-saver.ts` |
| Fórum | `services/forum.py`, `api/v1/forum.py` | `components/forum/`, `lib/forum.ts` |
| Avisos | `api/v1/notices.py` | `components/ClassNotices.tsx` |
| Fórmulas | | `components/MathText.tsx`, `lib/math-text.ts` |
| Quem está em cada turma | `services/classes.py` | |

As chaves de API do servidor MCP não alcançam essas rotas.
