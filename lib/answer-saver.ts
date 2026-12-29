export const LOGIN_EXPIRED =
  "Seu login venceu. Entre de novo em outra aba, sem fechar esta: as respostas são salvas em seguida.";

const NO_CONNECTION =
  "Sem conexão com o site. Não feche a página: tentamos de novo a cada poucos segundos.";

/** Resposta que ainda não está guardada no site. */
export interface PendingAnswer {
  value: string;
  /** Por que não foi salva; nulo enquanto espera a vez. */
  problem: string | null;
  /** O site não aceita este valor (um número mal escrito, por exemplo): só volta se mudar. */
  refused: boolean;
}

export type PendingAnswers = ReadonlyMap<string, PendingAnswer>;

/** Quanto do que a pessoa respondeu já está guardado no site. */
export function saveStatusText(pending: PendingAnswers): string {
  if (pending.size === 0) return "Tudo salvo";
  return [...pending.values()].some(({ problem }) => problem !== null)
    ? "Há resposta sem salvar"
    : "Salvando...";
}

export interface AnswerSaverOptions {
  send: (questionId: string, value: string) => Promise<void>;
  /** O que falta salvar mudou. */
  onChange: (pending: PendingAnswers) => void;
  /** A tentativa acabou no servidor e não aceita mais respostas. */
  onClosed: (message: string) => void;
  /**
   * O site não aceita esta resposta. Sem esta função, ela continua na fila, marcada, até a
   * pessoa a corrigir; com ela, sai da fila.
   */
  onRefused?: (message: string) => void;
  retryMs?: number;
}

/**
 * Guarda as respostas de uma prova ou atividade conforme a pessoa responde.
 *
 * Envia uma por vez, sempre a versão mais recente de cada questão. Sem conexão, ou com o
 * login vencido, a resposta continua na fila e é enviada de novo até chegar.
 */
export function createAnswerSaver({
  send,
  onChange,
  onClosed,
  onRefused,
  retryMs = 5000,
}: AnswerSaverOptions) {
  const pending = new Map<string, PendingAnswer>();
  let queue = Promise.resolve();
  let timer: ReturnType<typeof setTimeout> | undefined;
  let timerDue = Infinity;

  const notify = () => onChange(new Map(pending));

  function schedule(delayMs: number) {
    const due = Date.now() + delayMs;
    if (due >= timerDue) return;
    clearTimeout(timer);
    timerDue = due;
    timer = setTimeout(run, delayMs);
  }

  function run() {
    clearTimeout(timer);
    timerDue = Infinity;
    queue = queue.then(sendPending);
    return queue;
  }

  async function sendPending() {
    for (const [questionId, answer] of [...pending]) {
      // Mudou enquanto as anteriores eram enviadas: a versão nova já está na fila.
      if (pending.get(questionId) !== answer || answer.refused) continue;
      try {
        await send(questionId, answer.value);
        if (pending.get(questionId) === answer) pending.delete(questionId);
      } catch (error) {
        if (handleFailure(questionId, answer, error)) return;
      }
      notify();
    }
  }

  /** Devolve se é para parar: não adianta tentar as outras agora. */
  function handleFailure(
    questionId: string,
    answer: PendingAnswer,
    error: unknown,
  ): boolean {
    const { status = 0, message = "" } = error as {
      status?: number;
      message?: string;
    };
    if (status === 409) {
      pending.clear();
      notify();
      onClosed(message);
      return true;
    }
    if (status === 0 || status === 401 || status === 429 || status >= 500) {
      const problem = status === 401 ? LOGIN_EXPIRED : NO_CONNECTION;
      for (const [id, waiting] of pending) {
        if (!waiting.refused) pending.set(id, { ...waiting, problem });
      }
      notify();
      schedule(retryMs);
      return true;
    }
    if (pending.get(questionId) !== answer) return false;
    if (onRefused) {
      pending.delete(questionId);
      onRefused(message);
    } else {
      pending.set(questionId, { ...answer, problem: message, refused: true });
    }
    return false;
  }

  return {
    /** Põe a resposta na fila, para ser enviada em até `delayMs`. */
    set(questionId: string, value: string, delayMs = 0) {
      pending.set(questionId, { value, problem: null, refused: false });
      notify();
      schedule(delayMs);
    },
    /** Envia já o que falta. Devolve se ficou tudo salvo. */
    async flush(): Promise<boolean> {
      await run();
      return pending.size === 0;
    },
  };
}
