# Chamada pelo celular

Cada aluno marca a própria presença com o celular dele, sem senha, e a equipe lança à mão quem precisar. As duas marcações entram na mesma lista, em **Painel > Chamada**, que se atualiza sozinha em todas as telas abertas.

## Na primeira aula

1. A equipe cria a aula em **Chamada** e clica em **Mostrar o QR Code**, no computador ligado ao projetor.
2. O aluno aponta a câmera para o código, entra na conta e toca em **Cadastrar este celular**. Quem cadastrou antes, em **Painel > Presença**, só confirma.
3. O celular mostra o nome do aluno e fica à espera. Em **Celulares para confirmar**, alguém da equipe confere se é ele mesmo e confirma. A presença entra na hora.

O QR ocupa a tela inteira do computador, então confirme pelo celular ou por outro computador.

## Todo sábado

O aluno lê o QR, toca em **Confirmar presença** e desbloqueia o celular com a digital, o rosto ou a senha da tela. Não precisa entrar na conta.

## Regras

- O QR muda a cada 10 segundos, e cada código vale por mais 20 depois de sair da tela.
- Cada aluno tem um celular confirmado. Para trocar, ele cadastra o novo por ele mesmo, e a equipe confirma de novo. Até lá, vale o de antes.
- O mesmo aparelho não serve para dois colegas de turma.
- **O lançamento da equipe vale mais.** Quem lê o QR com falta ou justificativa já lançada não vira presente: a chamada mostra a tentativa, e a equipe decide.
- **Marcar presentes os que estão sem registro** não mexe em quem já marcou pelo celular nem em quem tem falta.
- Ao encerrar, o site pergunta quantos alunos estão na sala. Se o número não bate com o de presenças, ele pede para conferir pelo nome. Quem não tem registro fica com falta.

O celular precisa ter bloqueio de tela e Android 9 ou iOS 16, ou mais novo. Para os outros, a equipe marca à mão.

## O que ela não impede

Alguém na sala ainda pode mandar o código a um colega e ele abrir em segundos, ou emprestar o próprio celular desbloqueado. Nenhum dos dois passa pela contagem da sala: por isso vale contar.

## O endereço do site

O cadastro fica preso ao domínio de `FRONTEND_URL`. **Se o site mudar de endereço, todos cadastram o celular de novo.** Se ele for para um domínio do IMPA Tech, é melhor mudar antes da primeira aula. Pela mesma razão, a presença não funciona nas prévias da Vercel, que têm outros endereços.

## O que fica guardado

A chave pública do celular, o tipo do aparelho (Android, iPhone ou iPad), quem o confirmou e quando. A digital, o rosto e a senha da tela não saem do aparelho.

## No código

| Parte | API (`api/app/`) | Site |
|---|---|---|
| QR, trava da chamada e marcação | `services/attendance.py` | `components/attendance/RoomQr.tsx`, `use-room-qr.ts` |
| Passkey do celular | `services/passkeys.py`, `api/v1/checkin.py` | `lib/checkin.ts`, `components/attendance/PhoneCheckin.tsx` (página `/presenca`), `MyPhone.tsx` |
| Lista, confirmação e encerramento | `api/v1/academic.py` | `components/attendance/SessionRoll.tsx`, `use-roll.ts` |

Tudo o que muda a chamada passa por `lock_session`, uma requisição de cada vez. Os testes usam um celular de mentira que assina de verdade (`api/tests/soft_phone.py`).
