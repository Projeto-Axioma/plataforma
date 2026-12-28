/** Senha esquecida: o endereço que o ADM manda e a mensagem pronta que vai com ele. */

import type { PasswordResetLink } from "@/lib/api";

const DATE_TIME = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

/** "28/12/2026 às 19:43", no horário de Brasília. */
export function dateTimeText(iso: string): string {
  return DATE_TIME.format(new Date(iso)).replace(", ", " às ");
}

/**
 * O código vai depois do "#": o navegador não manda essa parte ao servidor, então ela não
 * fica nos registros de acesso do site.
 */
export function newPasswordUrl(origin: string, code: string): string {
  return `${origin}/recuperar-senha/nova#codigo=${code}`;
}

/** Código que veio no endereço, sem o que o programa de e-mail tenha colado no fim. */
export function codeFromHash(hash: string): string | null {
  return /^#codigo=([\w-]{16,})/.exec(hash)?.[1] ?? null;
}

export function passwordResetMessage(
  link: PasswordResetLink,
  origin: string,
): { subject: string; body: string } {
  return {
    subject: "Axioma: link para criar uma senha nova",
    body: `Olá, ${link.full_name}!

Recebemos um pedido de senha nova para a sua conta no site do Axioma. Para criar a senha, abra este link:

${newPasswordUrl(origin, link.code)}

O link vale até ${dateTimeText(link.expires_at)} e só pode ser usado uma vez. Se não foi você que pediu, ignore esta mensagem: a sua senha continua a mesma.

Equipe do Axioma`,
  };
}

/** Abre o programa de e-mail com a mensagem escrita. */
export function mailtoUrl(
  to: string,
  message: { subject: string; body: string },
): string {
  const address = encodeURIComponent(to).replace("%40", "@");
  const body = message.body.replaceAll("\n", "\r\n");
  return `mailto:${address}?subject=${encodeURIComponent(message.subject)}&body=${encodeURIComponent(body)}`;
}
