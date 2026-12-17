/**
 * Sincroniza as fotos do site com as pastas Fotos_Site do Google Drive.
 *
 * Para cada espaço de `config/media.ts` com `src` preenchido, procura nas
 * pastas indicadas uma imagem cujo nome começa pelo `slotCode`
 * (ex.: "HERO_01 - aula de sábado.jpg") e grava o arquivo em `targetPath`.
 * Havendo mais de uma, vale a modificada por último. Espaço sem foto válida no
 * Drive fica com o arquivo que já está no repositório.
 *
 * Sem pastas ou sem credencial configuradas, o script não altera nada e sai
 * com código 0, para não travar o deploy. Erros viram avisos pelo mesmo motivo.
 * Com DRIVE_SYNC_STRICT=1, esses casos encerram com código 1.
 *
 * Uso:
 *   npm run sync:fotos
 *   npm run sync:fotos -- --dry-run    mostra o que faria, sem gravar
 *
 * Variáveis de ambiente:
 *   DRIVE_FOTOS_SITE_FOLDER_IDS  IDs das pastas Fotos_Site, separados por vírgula
 *   GOOGLE_OAUTH_ACCESS_TOKEN    token com escopo drive.readonly (no CI vem do
 *                                google-github-actions/auth)
 *   GOOGLE_SERVICE_ACCOUNT_JSON  alternativa local: conteúdo do JSON de uma
 *                                conta de serviço. Nunca commitar esse arquivo.
 *   DRIVE_SYNC_STRICT            "1" para falhar em vez de avisar
 *   DRIVE_API_BASE               só para testes (padrão: https://www.googleapis.com)
 *
 * Configuração e convenções: docs/integracao-drive.md
 */
import { createHash, createSign } from "node:crypto";
import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { MEDIA_SLOTS } from "../config/media.ts";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const PUBLIC_DIR = path.join(ROOT, "public");
const DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly";
const DEFAULT_API_BASE = "https://www.googleapis.com";
const DEFAULT_TOKEN_URI = "https://oauth2.googleapis.com/token";
const MAX_BYTES = 10 * 1024 * 1024;
const FOLDER_ID = /^[A-Za-z0-9_-]{10,200}$/;
const MIME_BY_EXTENSION: Record<string, string> = {
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
};

interface DriveFile {
  id: string;
  name: string;
  mimeType: string;
  modifiedTime: string;
  size?: string;
  md5Checksum?: string;
}

interface ServiceAccountKey {
  client_email?: string;
  private_key?: string;
  private_key_id?: string;
  token_uri?: string;
}

type SlotStatus = "atualizada" | "sem mudança" | "mantida";

class SyncError extends Error {}

const dryRun = process.argv.includes("--dry-run");
const strict = process.env.DRIVE_SYNC_STRICT === "1";
const onGitHubActions = process.env.GITHUB_ACTIONS === "true";

function log(message: string): void {
  console.log(`[sync:fotos] ${message}`);
}

function warn(message: string): void {
  if (onGitHubActions) {
    // Comando de workflow: aparece como aviso no resumo do job.
    const escaped = message
      .replace(/%/g, "%25")
      .replace(/\r/g, "%0D")
      .replace(/\n/g, "%0A");
    console.log(`::warning title=sync:fotos::${escaped}`);
  } else {
    console.warn(`[sync:fotos] aviso: ${message}`);
  }
}

/** Nome vindo do Drive vai para o log sem quebra de linha nem caractere de controle. */
function clean(text: string): string {
  return Array.from(text, (char) => {
    const code = char.codePointAt(0) ?? 0;
    const control =
      code < 0x20 || (code >= 0x7f && code <= 0x9f) || code === 0x2028 || code === 0x2029;
    return control ? " " : char;
  })
    .join("")
    .slice(0, 200);
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function skipOrFail(message: string): void {
  if (strict) throw new SyncError(message);
  log(`${message} Nada foi alterado.`);
}

function readFolderIds(): string[] {
  const ids = (process.env.DRIVE_FOTOS_SITE_FOLDER_IDS ?? "")
    .split(/[\s,]+/)
    .filter(Boolean);
  const invalid = ids.filter((id) => !FOLDER_ID.test(id));
  if (invalid.length > 0) {
    throw new SyncError(
      `ID de pasta inválido em DRIVE_FOTOS_SITE_FOLDER_IDS: ${invalid.map(clean).join(", ")}.`,
    );
  }
  return [...new Set(ids)];
}

/** Aceita só https, com exceção de localhost (usado nos testes). */
function checkedUrl(raw: string): string {
  const url = new URL(raw);
  const local = url.hostname === "127.0.0.1" || url.hostname === "localhost";
  if (url.protocol !== "https:" && !(local && url.protocol === "http:")) {
    throw new SyncError(`endereço recusado, use https: ${url.origin}.`);
  }
  return url.href.replace(/\/+$/, "");
}

async function describeHttpError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as {
      error?: string | { message?: string };
      error_description?: string;
    };
    const message =
      typeof body.error === "string"
        ? [body.error, body.error_description].filter(Boolean).join(": ")
        : body.error?.message;
    return message ? ` (${clean(message)})` : "";
  } catch {
    return "";
  }
}

async function getAccessToken(): Promise<string | null> {
  const token = process.env.GOOGLE_OAUTH_ACCESS_TOKEN?.trim();
  if (token) return token;

  const keyJson = process.env.GOOGLE_SERVICE_ACCOUNT_JSON?.trim();
  if (!keyJson) return null;

  let key: ServiceAccountKey;
  try {
    key = JSON.parse(keyJson) as ServiceAccountKey;
  } catch {
    throw new SyncError("GOOGLE_SERVICE_ACCOUNT_JSON não contém um JSON válido.");
  }
  if (!key.client_email || !key.private_key) {
    throw new SyncError("GOOGLE_SERVICE_ACCOUNT_JSON está sem client_email ou private_key.");
  }
  return exchangeServiceAccountKey(
    key.client_email,
    key.private_key,
    key.private_key_id,
    key.token_uri || DEFAULT_TOKEN_URI,
  );
}

/** Troca uma chave de conta de serviço por um token (fluxo JWT bearer do OAuth 2.0). */
async function exchangeServiceAccountKey(
  clientEmail: string,
  privateKey: string,
  keyId: string | undefined,
  tokenUri: string,
): Promise<string> {
  const audience = checkedUrl(tokenUri);
  const now = Math.floor(Date.now() / 1000);
  const encode = (value: object) => Buffer.from(JSON.stringify(value)).toString("base64url");
  const header = encode(keyId ? { alg: "RS256", typ: "JWT", kid: keyId } : { alg: "RS256", typ: "JWT" });
  const claims = encode({ iss: clientEmail, scope: DRIVE_SCOPE, aud: audience, iat: now, exp: now + 600 });
  const unsigned = `${header}.${claims}`;

  let signature: string;
  try {
    signature = createSign("RSA-SHA256").update(unsigned).sign(privateKey).toString("base64url");
  } catch {
    throw new SyncError("não foi possível assinar com a private_key da conta de serviço.");
  }

  let response: Response;
  try {
    response = await fetch(audience, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer",
        assertion: `${unsigned}.${signature}`,
      }),
      signal: AbortSignal.timeout(30_000),
    });
  } catch (error) {
    throw new SyncError(`falha de rede ao pedir o token: ${errorMessage(error)}.`);
  }
  if (!response.ok) {
    throw new SyncError(
      `a conta de serviço não obteve token: HTTP ${response.status}${await describeHttpError(response)}.`,
    );
  }
  const data = (await response.json()) as { access_token?: unknown };
  if (typeof data.access_token !== "string" || data.access_token === "") {
    throw new SyncError("a resposta do servidor de token veio sem access_token.");
  }
  return data.access_token;
}

async function driveGet(accessToken: string, pathAndQuery: string, action: string): Promise<Response> {
  const base = checkedUrl(process.env.DRIVE_API_BASE || DEFAULT_API_BASE);
  let response: Response;
  try {
    response = await fetch(`${base}${pathAndQuery}`, {
      headers: { Authorization: `Bearer ${accessToken}` },
      signal: AbortSignal.timeout(60_000),
    });
  } catch (error) {
    throw new SyncError(`falha de rede ao ${action}: ${errorMessage(error)}.`);
  }
  if (!response.ok) {
    throw new SyncError(`falha ao ${action}: HTTP ${response.status}${await describeHttpError(response)}.`);
  }
  return response;
}

/**
 * Confere se a pasta existe e é visível para a credencial. Sem isso, uma
 * pasta não compartilhada passaria por pasta vazia.
 */
async function folderName(accessToken: string, folderId: string): Promise<string> {
  const response = await driveGet(
    accessToken,
    `/drive/v3/files/${folderId}?fields=id,name,mimeType&supportsAllDrives=true`,
    `abrir a pasta ${folderId}`,
  );
  const folder = (await response.json()) as { name?: string; mimeType?: string };
  if (folder.mimeType !== "application/vnd.google-apps.folder") {
    throw new SyncError(`o ID ${folderId} não é de uma pasta.`);
  }
  return clean(folder.name ?? folderId);
}

async function listImages(accessToken: string, folderId: string): Promise<DriveFile[]> {
  const files: DriveFile[] = [];
  let pageToken = "";
  do {
    const query = new URLSearchParams({
      q: `'${folderId}' in parents and trashed = false and mimeType contains 'image/'`,
      fields: "nextPageToken, files(id, name, mimeType, modifiedTime, size, md5Checksum)",
      pageSize: "1000",
      supportsAllDrives: "true",
      includeItemsFromAllDrives: "true",
    });
    if (pageToken) query.set("pageToken", pageToken);
    const response = await driveGet(accessToken, `/drive/v3/files?${query}`, `listar a pasta ${folderId}`);
    const page = (await response.json()) as { files?: DriveFile[]; nextPageToken?: string };
    files.push(...(page.files ?? []));
    pageToken = page.nextPageToken ?? "";
  } while (pageToken);
  return files;
}

function matchesSlot(fileName: string, slotCode: string): boolean {
  const name = fileName.trim().toUpperCase();
  const code = slotCode.toUpperCase();
  return name.startsWith(code) && !/[A-Z0-9]/.test(name.charAt(code.length));
}

function resolveTarget(targetPath: string): string {
  const target = path.resolve(ROOT, targetPath);
  if (!target.startsWith(PUBLIC_DIR + path.sep)) {
    throw new SyncError(`targetPath fora de public/: ${targetPath}.`);
  }
  return target;
}

function md5(bytes: Buffer): string {
  return createHash("md5").update(bytes).digest("hex");
}

function hasSignature(mimeType: string, bytes: Buffer): boolean {
  switch (mimeType) {
    case "image/jpeg":
      return bytes.length > 3 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff;
    case "image/png":
      return bytes
        .subarray(0, 8)
        .equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]));
    case "image/webp":
      return (
        bytes.toString("latin1", 0, 4) === "RIFF" && bytes.toString("latin1", 8, 12) === "WEBP"
      );
    default:
      return false;
  }
}

/** Procura latitude ou longitude no bloco EXIF de um JPEG. */
function jpegHasGpsCoordinates(bytes: Buffer): boolean {
  let offset = 2; // depois do marcador SOI (FF D8)
  while (offset + 4 <= bytes.length && bytes[offset] === 0xff) {
    const marker = bytes[offset + 1];
    if (marker === 0xda || marker === 0xd9) break; // começo dos dados da imagem
    const length = bytes.readUInt16BE(offset + 2);
    const start = offset + 4;
    if (marker === 0xe1 && bytes.toString("latin1", start, start + 6) === "Exif\0\0") {
      return tiffHasGpsCoordinates(bytes.subarray(start + 6, offset + 2 + length));
    }
    offset += 2 + length;
  }
  return false;
}

function tiffHasGpsCoordinates(tiff: Buffer): boolean {
  try {
    const little = tiff.toString("latin1", 0, 2) === "II";
    const u16 = (at: number) => (little ? tiff.readUInt16LE(at) : tiff.readUInt16BE(at));
    const u32 = (at: number) => (little ? tiff.readUInt32LE(at) : tiff.readUInt32BE(at));
    const tagValue = (ifd: number, tag: number): number | null => {
      const count = u16(ifd);
      for (let i = 0; i < count; i += 1) {
        const entry = ifd + 2 + i * 12;
        if (u16(entry) === tag) return u32(entry + 8);
      }
      return null;
    };
    const gpsIfd = tagValue(u32(4), 0x8825);
    if (gpsIfd === null) return false;
    // 0x0002 = GPSLatitude, 0x0004 = GPSLongitude
    return tagValue(gpsIfd, 0x0002) !== null || tagValue(gpsIfd, 0x0004) !== null;
  } catch {
    // EXIF ilegível: na dúvida, trata como se tivesse localização.
    return true;
  }
}

async function writeAtomically(target: string, bytes: Buffer): Promise<void> {
  await mkdir(path.dirname(target), { recursive: true });
  const temporary = `${target}.${process.pid}.tmp`;
  try {
    await writeFile(temporary, bytes);
    await rename(temporary, target);
  } finally {
    await rm(temporary, { force: true });
  }
}

async function syncSlot(
  accessToken: string,
  slotCode: string,
  targetPath: string,
  files: DriveFile[],
): Promise<{ status: SlotStatus; detail: string }> {
  const target = resolveTarget(targetPath);
  const expectedMime = MIME_BY_EXTENSION[path.extname(target).toLowerCase()];
  if (!expectedMime) throw new SyncError(`extensão não suportada em ${targetPath}.`);

  const candidates = files
    .filter((file) => matchesSlot(file.name, slotCode))
    .sort((a, b) => Date.parse(b.modifiedTime) - Date.parse(a.modifiedTime));
  const usable: DriveFile[] = [];
  for (const file of candidates) {
    if (file.mimeType !== expectedMime) {
      warn(`${slotCode}: "${clean(file.name)}" é ${clean(file.mimeType)}, mas ${targetPath} espera ${expectedMime}. Ignorada.`);
    } else if (Number(file.size ?? 0) > MAX_BYTES) {
      warn(`${slotCode}: "${clean(file.name)}" passa de ${MAX_BYTES / 1024 / 1024} MB. Ignorada.`);
    } else {
      usable.push(file);
    }
  }

  const chosen = usable[0];
  if (!chosen) return { status: "mantida", detail: "sem foto utilizável no Drive; vale o arquivo do repositório." };
  const name = clean(chosen.name);
  if (usable.length > 1) {
    log(`${slotCode}: ${usable.length} fotos com esse código; vale a mais recente, "${name}".`);
  }

  const current = await readFile(target).catch(() => null);
  if (current && chosen.md5Checksum && md5(current) === chosen.md5Checksum) {
    return { status: "sem mudança", detail: `"${name}" já é a foto publicada.` };
  }
  if (dryRun) return { status: "atualizada", detail: `seria substituída por "${name}" (--dry-run).` };

  const response = await driveGet(
    accessToken,
    `/drive/v3/files/${encodeURIComponent(chosen.id)}?alt=media&supportsAllDrives=true`,
    `baixar "${name}"`,
  );
  const bytes = Buffer.from(await response.arrayBuffer());
  if (bytes.length > MAX_BYTES) throw new SyncError(`"${name}" passa do limite de tamanho.`);
  if (!hasSignature(expectedMime, bytes)) {
    throw new SyncError(`"${name}" não é um ${expectedMime} válido. Vale o arquivo do repositório.`);
  }
  if (expectedMime === "image/jpeg" && jpegHasGpsCoordinates(bytes)) {
    throw new SyncError(
      `"${name}" tem coordenadas de GPS nos metadados. Exporte sem localização e substitua no Drive. Vale o arquivo do repositório.`,
    );
  }
  await writeAtomically(target, bytes);
  return { status: "atualizada", detail: `"${name}" (${Math.round(bytes.length / 1024)} KB).` };
}

async function main(): Promise<void> {
  const folderIds = readFolderIds();
  if (folderIds.length === 0) {
    skipOrFail("DRIVE_FOTOS_SITE_FOLDER_IDS não está definida.");
    return;
  }
  const accessToken = await getAccessToken();
  if (!accessToken) {
    skipOrFail("Sem credencial do Google (GOOGLE_OAUTH_ACCESS_TOKEN ou GOOGLE_SERVICE_ACCOUNT_JSON).");
    return;
  }

  const files: DriveFile[] = [];
  for (const folderId of folderIds) {
    const name = await folderName(accessToken, folderId);
    const images = await listImages(accessToken, folderId);
    log(`pasta "${name}" (${folderId}): ${images.length} imagem(ns).`);
    files.push(...images);
  }
  for (const file of files) {
    if (!MEDIA_SLOTS.some((slot) => matchesSlot(file.name, slot.slotCode))) {
      log(`"${clean(file.name)}" não começa com o código de nenhum espaço. Ignorada.`);
    }
  }

  const counts: Record<SlotStatus | "com erro", number> = {
    atualizada: 0,
    "sem mudança": 0,
    mantida: 0,
    "com erro": 0,
  };
  for (const slot of MEDIA_SLOTS) {
    if (!slot.src) {
      log(`${slot.slotCode}: src é null em config/media.ts. Ignorado.`);
      continue;
    }
    try {
      const result = await syncSlot(accessToken, slot.slotCode, slot.targetPath, files);
      counts[result.status] += 1;
      log(`${slot.slotCode}: ${result.status}, ${result.detail}`);
    } catch (error) {
      counts["com erro"] += 1;
      warn(`${slot.slotCode}: ${errorMessage(error)}`);
    }
  }
  log(
    `resumo${dryRun ? " (--dry-run, nada gravado)" : ""}: ${counts.atualizada} atualizada(s), ` +
      `${counts["sem mudança"]} sem mudança, ${counts.mantida} mantida(s) do repositório, ` +
      `${counts["com erro"]} com erro.`,
  );
  if (strict && counts["com erro"] > 0) {
    throw new SyncError(`${counts["com erro"]} espaço(s) com erro.`);
  }
}

main().catch((error: unknown) => {
  if (strict) {
    console.error(`[sync:fotos] erro: ${errorMessage(error)}`);
    process.exitCode = 1;
    return;
  }
  warn(`${errorMessage(error)} O build segue com as fotos do repositório.`);
});
