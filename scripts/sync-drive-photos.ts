/**
 * Sincroniza as fotos do site com as pastas Fotos_Site do Google Drive.
 *
 * Para cada espaço de `config/media.ts` com `src` preenchido, procura nas
 * pastas indicadas uma imagem cujo nome começa pelo `slotCode`
 * (ex.: "HERO_01 - aula de sábado.jpg") e grava o arquivo em `targetPath`.
 * Havendo mais de uma, vale a modificada por último. Espaço sem foto válida no
 * Drive fica com o arquivo que já está no repositório.
 *
 * Antes de gravar, cada imagem é regravada sem metadados (EXIF, localização GPS,
 * XMP, IPTC, comentários, miniaturas, texto de PNG, modelo do aparelho, data). A
 * regravação é feita bloco a bloco, sem recodificar os pixels, então a qualidade
 * não muda. Ficam só os blocos necessários para exibir a foto: dados da imagem,
 * paleta, transparência, animação e perfil de cor. Num JPEG com orientação EXIF
 * diferente de 1, fica um EXIF mínimo só com a orientação, para a foto não girar.
 * PNG e WebP com orientação EXIF diferente de 1 são recusados: exporte já girados.
 *
 * O download é interrompido ao passar de 5 MB, sem esperar o arquivo inteiro.
 *
 * Sem pastas ou sem credencial configuradas, o script não altera nada e sai
 * com código 0, para não travar o deploy. Erros viram avisos pelo mesmo motivo.
 * Com DRIVE_SYNC_STRICT=1, esses casos encerram com código 1.
 *
 * Uso:
 *   npm run sync:fotos
 *   npm run sync:fotos -- --dry-run    baixa, confere e regrava na memória, mostra
 *                                      o que mudaria e não grava nada. Serve de
 *                                      prévia para aprovação antes da publicação.
 *
 * Argumento desconhecido encerra com código 2, para um erro de digitação em
 * "--dry-run" não virar uma gravação de verdade.
 *
 * Variáveis de ambiente:
 *   DRIVE_FOTOS_SITE_FOLDER_IDS  IDs das pastas Fotos_Site, separados por vírgula
 *   GOOGLE_OAUTH_ACCESS_TOKEN    token com escopo drive.readonly (no CI vem do
 *                                google-github-actions/auth)
 *   GOOGLE_SERVICE_ACCOUNT_JSON  alternativa local: conteúdo do JSON de uma
 *                                conta de serviço. Nunca commitar esse arquivo.
 *   DRIVE_SYNC_STRICT            "1" para falhar em vez de avisar
 *   DRIVE_API_BASE               só para testes, e só com localhost, 127.0.0.1 ou
 *                                [::1]. Qualquer outro endereço é recusado, porque
 *                                o token do Drive é enviado a esse endereço.
 *                                Sem a variável, vale https://www.googleapis.com.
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
const MAX_BYTES = 5 * 1024 * 1024;
const LOCAL_HOSTNAMES = new Set(["localhost", "127.0.0.1", "[::1]"]);
const KNOWN_ARGUMENTS = new Set(["--dry-run"]);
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

const unknownArguments = process.argv.slice(2).filter((argument) => !KNOWN_ARGUMENTS.has(argument));
if (unknownArguments.length > 0) {
  console.error(
    `[sync:fotos] argumento desconhecido: ${unknownArguments.map(clean).join(", ")}. ` +
      "Use --dry-run ou nenhum argumento. Nada foi alterado.",
  );
  process.exit(2);
}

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
  const local = LOCAL_HOSTNAMES.has(url.hostname);
  if (url.protocol !== "https:" && !(local && url.protocol === "http:")) {
    throw new SyncError(`endereço recusado, use https: ${url.origin}.`);
  }
  return url.href.replace(/\/+$/, "");
}

/**
 * Endereço da API do Drive. O token de acesso vai em cada requisição a esse
 * endereço, então DRIVE_API_BASE (que existe só para testes) só vale para a
 * própria máquina. Qualquer outro endereço seria um desvio do token.
 */
function driveApiBase(): string {
  const raw = process.env.DRIVE_API_BASE?.trim();
  if (!raw) return DEFAULT_API_BASE;
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new SyncError("DRIVE_API_BASE não é um endereço válido. Remova a variável para usar o Drive de verdade.");
  }
  const local = LOCAL_HOSTNAMES.has(url.hostname);
  const webScheme = url.protocol === "http:" || url.protocol === "https:";
  if (!local || !webScheme || url.username !== "" || url.password !== "") {
    throw new SyncError(
      `DRIVE_API_BASE só aceita localhost, 127.0.0.1 ou [::1] (sem usuário nem senha); recusado: ${clean(url.origin)}. ` +
        "Remova a variável para usar o Drive de verdade.",
    );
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
  const base = driveApiBase();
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

function formatSize(bytes: number): string {
  return bytes < 1024 ? `${bytes} bytes` : `${Math.round(bytes / 1024)} KB`;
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

/**
 * Lê do bloco TIFF de um EXIF a orientação (tag 0x0112) e se há coordenadas de
 * GPS. A localização só entra no relatório; o bloco inteiro é descartado de
 * qualquer jeito.
 */
function readExif(tiff: Buffer): { orientation: number | null; hasGps: boolean } {
  try {
    const little = tiff.toString("latin1", 0, 2) === "II";
    if (!little && tiff.toString("latin1", 0, 2) !== "MM") throw new Error("cabeçalho TIFF inválido");
    const u16 = (at: number) => (little ? tiff.readUInt16LE(at) : tiff.readUInt16BE(at));
    const u32 = (at: number) => (little ? tiff.readUInt32LE(at) : tiff.readUInt32BE(at));
    const findEntry = (ifd: number, tag: number): number | null => {
      const count = u16(ifd);
      for (let i = 0; i < count; i += 1) {
        const entry = ifd + 2 + i * 12;
        if (u16(entry) === tag) return entry;
      }
      return null;
    };
    const ifd0 = u32(4);
    const orientationEntry = findEntry(ifd0, 0x0112);
    // Um SHORT cabe no campo de valor de 4 bytes, alinhado à esquerda nas duas ordens de bytes.
    const orientation = orientationEntry === null ? null : u16(orientationEntry + 8);
    const gpsEntry = findEntry(ifd0, 0x8825);
    let hasGps = false;
    if (gpsEntry !== null) {
      const gpsIfd = u32(gpsEntry + 8);
      // 0x0002 = GPSLatitude, 0x0004 = GPSLongitude
      hasGps = findEntry(gpsIfd, 0x0002) !== null || findEntry(gpsIfd, 0x0004) !== null;
    }
    return { orientation, hasGps };
  } catch {
    // EXIF ilegível: na dúvida, trata como se tivesse localização.
    return { orientation: null, hasGps: true };
  }
}

/** EXIF de 36 bytes que guarda só a orientação, para a foto não girar sem os demais metadados. */
function minimalExifSegment(orientation: number): Buffer {
  const segment = Buffer.alloc(36);
  segment.writeUInt16BE(0xffe1, 0); // APP1
  segment.writeUInt16BE(34, 2); // tamanho do bloco, sem contar o marcador
  segment.write("Exif\0\0", 4, "latin1");
  segment.write("MM", 10, "latin1"); // TIFF, big-endian
  segment.writeUInt16BE(42, 12);
  segment.writeUInt32BE(8, 14); // o IFD0 começa 8 bytes depois do início do TIFF
  segment.writeUInt16BE(1, 18); // uma entrada no IFD0
  segment.writeUInt16BE(0x0112, 20); // Orientation
  segment.writeUInt16BE(3, 22); // tipo SHORT
  segment.writeUInt32BE(1, 24); // um valor
  segment.writeUInt16BE(orientation, 28);
  segment.writeUInt32BE(0, 32); // sem próximo IFD
  return segment;
}

/** A imagem regravada, com o que saiu dela. */
interface Sanitized {
  bytes: Buffer;
  removedBytes: number;
  hadGps: boolean;
}

function malformed(format: string, why: string): SyncError {
  return new SyncError(`${format} malformado (${why}).`);
}

function refuseExifOrientation(format: string, orientation: number | null): void {
  if (orientation !== null && orientation > 1) {
    throw new SyncError(
      `${format} com orientação EXIF ${orientation}: sem o EXIF a foto apareceria girada. Exporte a foto já girada e substitua no Drive.`,
    );
  }
}

/**
 * Marcadores JPEG com corpo que carregam a imagem e por isso ficam: SOF0..SOF15
 * (cabeçalho do quadro), DHT, DAC, DQT, DNL e DRI. É uma lista de permissão: qualquer
 * outro marcador com corpo (reservados 0x02..0xBF, JPG 0xC8, DHP, EXP, JPG0..JPG13
 * e as extensões) é descartado, porque não serve para exibir a foto e poderia
 * esconder dados.
 */
function isJpegCodingMarker(marker: number): boolean {
  if (marker >= 0xc0 && marker <= 0xcf) return marker !== 0xc8;
  return marker === 0xdb || marker === 0xdc || marker === 0xdd;
}

/** SOF0..SOF15: o cabeçalho do quadro (0xC4, 0xC8 e 0xCC ficam de fora da faixa). */
function isJpegFrameMarker(marker: number): boolean {
  return marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc;
}

/**
 * JPEG: copia os blocos de imagem sem mexer neles e descarta o resto. Saem
 * EXIF, XMP, IPTC/Photoshop, comentários, miniatura do JFIF, blocos de
 * fabricante, marcadores reservados e tudo o que vem depois do fim da imagem
 * (fotos extras de celular, como vídeo de foto em movimento e mapa de
 * profundidade). Ficam o cabeçalho JFIF (sem miniatura), o perfil de cor ICC,
 * o bloco Adobe (só os 12 bytes do formato) e os blocos de codificação.
 * Sem cabeçalho de quadro e sem scan não há imagem, e o arquivo é recusado.
 */
function sanitizeJpeg(bytes: Buffer): Sanitized {
  const out: Buffer[] = [bytes.subarray(0, 2)];
  let orientation: number | null = null;
  let hasGps = false;
  let exifPosition = -1;
  let finished = false;
  let sawFrame = false;
  let sawScan = false;
  let offset = 2;

  while (offset < bytes.length) {
    if (bytes[offset] !== 0xff) throw malformed("JPEG", `marcador esperado na posição ${offset}`);
    const marker = bytes[offset + 1];
    if (marker === 0xff) {
      offset += 1; // bytes de preenchimento antes do marcador
      continue;
    }
    if (marker === 0xd9) {
      out.push(Buffer.from([0xff, 0xd9]));
      finished = true;
      break;
    }
    if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd8)) {
      out.push(bytes.subarray(offset, offset + 2)); // marcadores sem corpo
      offset += 2;
      continue;
    }
    if (offset + 4 > bytes.length) throw malformed("JPEG", "arquivo truncado");
    const length = bytes.readUInt16BE(offset + 2);
    const end = offset + 2 + length;
    if (length < 2 || end > bytes.length) throw malformed("JPEG", "bloco com tamanho inválido");
    const payload = bytes.subarray(offset + 4, end);

    if (marker === 0xda) {
      // Início do scan: o cabeçalho e os dados comprimidos vão inteiros, até o próximo marcador de verdade.
      sawScan = true;
      let next = end;
      while (next < bytes.length) {
        if (bytes[next] !== 0xff) {
          next += 1;
        } else if (bytes[next + 1] === 0x00 || (bytes[next + 1] >= 0xd0 && bytes[next + 1] <= 0xd7)) {
          next += 2; // byte FF "escapado" ou marcador de reinício
        } else if (bytes[next + 1] === 0xff) {
          next += 1;
        } else {
          break;
        }
      }
      out.push(bytes.subarray(offset, next));
      offset = next;
      continue;
    }

    if (marker === 0xe0) {
      if (payload.toString("latin1", 0, 5) === "JFIF\0" && payload.length >= 14) {
        const jfif = Buffer.concat([Buffer.from([0xff, 0xe0, 0x00, 0x10]), payload.subarray(0, 14)]);
        jfif[16] = 0; // sem miniatura
        jfif[17] = 0;
        out.push(jfif);
      }
    } else if (marker === 0xe1) {
      if (payload.toString("latin1", 0, 6) === "Exif\0\0") {
        const exif = readExif(payload.subarray(6));
        orientation = exif.orientation ?? orientation;
        hasGps = hasGps || exif.hasGps;
        if (exifPosition < 0) exifPosition = out.length;
      }
    } else if (marker === 0xe2) {
      if (payload.toString("latin1", 0, 12) === "ICC_PROFILE\0") out.push(bytes.subarray(offset, end));
    } else if (marker === 0xee) {
      // Bloco Adobe: "Adobe", versão, duas palavras de opções e a transformação de cor, 12
      // bytes. Vai um bloco novo só com esses 12 bytes; o que sobrar é descartado, e um bloco
      // mais curto não é um bloco Adobe completo e não é copiado.
      if (payload.length >= 12 && payload.toString("latin1", 0, 5) === "Adobe") {
        out.push(Buffer.concat([Buffer.from([0xff, 0xee, 0x00, 0x0e]), payload.subarray(0, 12)]));
      }
    } else if (isJpegCodingMarker(marker)) {
      if (isJpegFrameMarker(marker)) sawFrame = true;
      out.push(bytes.subarray(offset, end)); // SOFn, DHT, DAC, DQT, DNL e DRI
    }
    // Todo o resto (comentário, blocos de aplicação além dos de cima, marcadores reservados
    // ou de extensão) é descartado.
    offset = end;
  }
  if (!finished) throw malformed("JPEG", "sem o marcador de fim");
  if (!sawFrame || !sawScan) {
    throw malformed("JPEG", "sem dados de imagem: falta o cabeçalho do quadro ou o scan");
  }

  if (orientation !== null && orientation > 1 && orientation <= 8) {
    out.splice(exifPosition < 0 ? 1 : exifPosition, 0, minimalExifSegment(orientation));
  }
  const result = Buffer.concat(out);
  return { bytes: result, removedBytes: Math.max(0, bytes.length - result.length), hadGps: hasGps };
}

/** Blocos de PNG que mudam o que aparece na tela. Todo o resto (texto, EXIF, data, XMP) sai. */
const PNG_KEPT_CHUNKS = new Set([
  "IHDR", "PLTE", "IDAT", "IEND", "tRNS", "gAMA", "cHRM", "sRGB", "iCCP", "cICP", "sBIT", "bKGD",
  "acTL", "fcTL", "fdAT",
]);

function sanitizePng(bytes: Buffer): Sanitized {
  const out: Buffer[] = [bytes.subarray(0, 8)];
  let hasGps = false;
  let finished = false;
  let sawImageData = false;
  let offset = 8;
  let index = 0;

  while (offset + 12 <= bytes.length) {
    const length = bytes.readUInt32BE(offset);
    const type = bytes.toString("latin1", offset + 4, offset + 8);
    const end = offset + 12 + length;
    if (end > bytes.length) throw malformed("PNG", `bloco ${type} truncado`);
    if (index === 0 && type !== "IHDR") throw malformed("PNG", "o primeiro bloco não é o IHDR");
    index += 1;
    if (type === "IDAT") sawImageData = true;
    if (type === "eXIf") {
      const exif = readExif(bytes.subarray(offset + 8, offset + 8 + length));
      refuseExifOrientation("PNG", exif.orientation);
      hasGps = hasGps || exif.hasGps;
    }
    if (PNG_KEPT_CHUNKS.has(type)) out.push(bytes.subarray(offset, end));
    offset = end;
    if (type === "IEND") {
      finished = true;
      break;
    }
  }
  if (!finished) throw malformed("PNG", "sem o bloco IEND");
  if (!sawImageData) throw malformed("PNG", "sem dados de imagem: nenhum bloco IDAT");
  const result = Buffer.concat(out);
  return { bytes: result, removedBytes: Math.max(0, bytes.length - result.length), hadGps: hasGps };
}

/** Blocos de WebP que mudam o que aparece na tela. EXIF e XMP saem; o VP8X é refeito sem as marcas deles. */
const WEBP_KEPT_CHUNKS = new Set(["VP8 ", "VP8L", "ICCP", "ALPH", "ANIM", "ANMF"]);
/** Blocos que carregam pixels: imagem com perda, sem perda ou um quadro de animação. */
const WEBP_IMAGE_CHUNKS = new Set(["VP8 ", "VP8L", "ANMF"]);
/** O VP8X tem sempre 10 bytes: opções (4), largura (3) e altura (3). */
const WEBP_VP8X_SIZE = 10;

function sanitizeWebp(bytes: Buffer): Sanitized {
  const riffEnd = 8 + bytes.readUInt32LE(4);
  if (riffEnd < 12 || riffEnd > bytes.length) throw malformed("WebP", "tamanho do RIFF inválido");
  const kept: Buffer[] = [];
  let hasGps = false;
  let sawImage = false;
  let offset = 12;

  while (offset + 8 <= riffEnd) {
    const type = bytes.toString("latin1", offset, offset + 4);
    const size = bytes.readUInt32LE(offset + 4);
    const dataEnd = offset + 8 + size;
    if (dataEnd > riffEnd) throw malformed("WebP", `bloco ${type} truncado`);
    const end = Math.min(dataEnd + (size % 2), riffEnd); // o byte de preenchimento só existe se o bloco for ímpar
    if (type === "EXIF") {
      let tiff = bytes.subarray(offset + 8, dataEnd);
      if (tiff.toString("latin1", 0, 6) === "Exif\0\0") tiff = tiff.subarray(6);
      const exif = readExif(tiff);
      refuseExifOrientation("WebP", exif.orientation);
      hasGps = hasGps || exif.hasGps;
    }
    if (type === "VP8X") {
      if (size !== WEBP_VP8X_SIZE) {
        throw malformed("WebP", `bloco VP8X com tamanho ${size}, e o formato exige ${WEBP_VP8X_SIZE}`);
      }
      const header = Buffer.from(bytes.subarray(offset, end));
      header[8] &= ~0x0c; // desmarca EXIF (0x08) e XMP (0x04) nas opções
      kept.push(header);
    } else if (WEBP_KEPT_CHUNKS.has(type)) {
      if (WEBP_IMAGE_CHUNKS.has(type)) sawImage = true;
      const chunk = bytes.subarray(offset, end);
      kept.push(chunk.length % 2 === 0 ? chunk : Buffer.concat([chunk, Buffer.alloc(1)]));
    }
    offset = end;
  }
  if (!sawImage) throw malformed("WebP", "sem dados de imagem: nenhum bloco VP8, VP8L ou ANMF");

  const body = Buffer.concat(kept);
  const header = Buffer.alloc(12);
  header.write("RIFF", 0, "latin1");
  header.writeUInt32LE(4 + body.length, 4);
  header.write("WEBP", 8, "latin1");
  const result = Buffer.concat([header, body]);
  return { bytes: result, removedBytes: Math.max(0, bytes.length - result.length), hadGps: hasGps };
}

/** Regrava a imagem só com o necessário para exibi-la. Lança SyncError se a estrutura estiver quebrada. */
function sanitizeImage(mimeType: string, bytes: Buffer): Sanitized {
  switch (mimeType) {
    case "image/jpeg":
      return sanitizeJpeg(bytes);
    case "image/png":
      return sanitizePng(bytes);
    case "image/webp":
      return sanitizeWebp(bytes);
    default:
      throw new SyncError(`tipo de imagem não suportado: ${mimeType}.`);
  }
}

/**
 * Lê o corpo da resposta e desiste assim que passa do limite, sem esperar o
 * resto chegar. O tamanho declarado pelo Drive (campo size e Content-Length)
 * não é confiável, então o que vale é a contagem dos bytes recebidos.
 */
async function readLimited(response: Response, limit: number, name: string): Promise<Buffer> {
  const tooBig = () => new SyncError(`"${name}" passa de ${limit / 1024 / 1024} MB. Download interrompido.`);
  const declared = Number(response.headers.get("content-length"));
  if (Number.isFinite(declared) && declared > limit) {
    await response.body?.cancel().catch(() => undefined);
    throw tooBig();
  }
  if (!response.body) throw new SyncError(`a resposta do download de "${name}" veio sem corpo.`);

  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let received = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      received += value.byteLength;
      if (received > limit) {
        await reader.cancel().catch(() => undefined);
        throw tooBig();
      }
      chunks.push(value);
    }
  } catch (error) {
    if (error instanceof SyncError) throw error;
    throw new SyncError(`falha de rede ao baixar "${name}": ${errorMessage(error)}.`);
  }
  return Buffer.concat(chunks, received);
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
  let original: Buffer;
  if (current && chosen.md5Checksum && md5(current) === chosen.md5Checksum) {
    // O Drive tem exatamente o arquivo do repositório: não precisa baixar de novo.
    original = current;
  } else {
    const response = await driveGet(
      accessToken,
      `/drive/v3/files/${encodeURIComponent(chosen.id)}?alt=media&supportsAllDrives=true`,
      `baixar "${name}"`,
    );
    original = await readLimited(response, MAX_BYTES, name);
  }
  if (!hasSignature(expectedMime, original)) {
    throw new SyncError(`"${name}" não é um ${expectedMime} válido. Vale o arquivo do repositório.`);
  }

  // A regravação sem metadados vale também no --dry-run: a prévia mostra o que seria publicado.
  let sanitized: Sanitized;
  try {
    sanitized = sanitizeImage(expectedMime, original);
  } catch (error) {
    throw new SyncError(`"${name}": ${errorMessage(error)} Vale o arquivo do repositório.`);
  }
  if (current && sanitized.bytes.equals(current)) {
    return { status: "sem mudança", detail: `"${name}" já é a foto publicada.` };
  }

  const removed =
    sanitized.removedBytes > 0
      ? `, ${formatSize(sanitized.removedBytes)} de metadados removidos${sanitized.hadGps ? " (incluía localização GPS)" : ""}`
      : "";
  const size = formatSize(sanitized.bytes.length);
  const fingerprint = createHash("sha256").update(sanitized.bytes).digest("hex").slice(0, 12);
  if (dryRun) {
    return {
      status: "atualizada",
      detail: `seria substituída por "${name}" (${size}${removed}; sha256 ${fingerprint}; --dry-run, nada gravado).`,
    };
  }
  await writeAtomically(target, sanitized.bytes);
  return { status: "atualizada", detail: `"${name}" (${size}${removed}; sha256 ${fingerprint}).` };
}

async function main(): Promise<void> {
  driveApiBase(); // recusa um DRIVE_API_BASE fora da máquina antes de ler qualquer credencial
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
