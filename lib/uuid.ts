const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** O texto tem o formato dos identificadores da API? Um endereço copiado pela metade não tem. */
export function isUuid(text: string): boolean {
  return UUID.test(text);
}
