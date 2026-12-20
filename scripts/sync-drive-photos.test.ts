/**
 * Testes de scripts/sync-drive-photos.ts (T-20, achado PRV-01).
 *
 * Rodam o script de verdade, como processo separado, contra um Drive falso em
 * 127.0.0.1. Cada teste monta uma cópia do repositório numa pasta temporária
 * (o script, um config/media.ts mínimo e a pasta public/), então nada do
 * repositório real é lido ou gravado e nenhuma rede externa é usada.
 *
 * Uso: npm run test:scripts
 */
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { mkdir, mkdtemp, readdir, readFile, rm, writeFile } from "node:fs/promises";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, describe, it } from "node:test";
import { fileURLToPath } from "node:url";

const SCRIPT_SOURCE = new URL("./sync-drive-photos.ts", import.meta.url);
const TOKEN = "token-de-teste";
const FOLDER_ID = "PASTAFOTOSITE01";
const MAX_BYTES = 5 * 1024 * 1024;

// ---------------------------------------------------------------------------
// Imagens de teste: estrutura válida (o script não decodifica pixels), com
// metadados "secretos" que não podem aparecer no arquivo gravado.
// ---------------------------------------------------------------------------

const SECRET_TEXTS = [
  "SecretCameraMaker",
  "COMENTARIO-SECRETO",
  "XMP-SECRETO",
  "IPTC-SECRETO",
  "AUTOR-SECRETO",
  "TRAILING-SECRETO",
  "RESERVADO-SECRETO",
  "ADOBE-EXTRA-SECRETO",
];

function segment(marker: number, payload: Buffer): Buffer {
  const header = Buffer.from([0xff, marker, 0, 0]);
  header.writeUInt16BE(payload.length + 2, 2);
  return Buffer.concat([header, payload]);
}

/** EXIF (little-endian) com fabricante, orientação e, opcionalmente, coordenadas de GPS. */
function exifPayload(options: { orientation: number; gps: boolean }): Buffer {
  const tiff = Buffer.alloc(146);
  tiff.write("II", 0, "latin1");
  tiff.writeUInt16LE(42, 2);
  tiff.writeUInt32LE(8, 4);
  const entries = options.gps ? 3 : 2;
  tiff.writeUInt16LE(entries, 8);
  const put = (at: number, tag: number, type: number, count: number, value: number, short = false) => {
    tiff.writeUInt16LE(tag, at);
    tiff.writeUInt16LE(type, at + 2);
    tiff.writeUInt32LE(count, at + 4);
    if (short) tiff.writeUInt16LE(value, at + 8);
    else tiff.writeUInt32LE(value, at + 8);
  };
  put(10, 0x010f, 2, 18, 80); // Make, ASCII, na posição 80
  put(22, 0x0112, 3, 1, options.orientation, true); // Orientation
  if (options.gps) put(34, 0x8825, 4, 1, 50); // GPSInfo, IFD na posição 50
  tiff.writeUInt32LE(0, 10 + entries * 12); // sem IFD1
  tiff.writeUInt16LE(2, 50); // IFD de GPS com 2 entradas
  put(52, 0x0002, 5, 3, 98); // GPSLatitude
  put(64, 0x0004, 5, 3, 122); // GPSLongitude
  tiff.write("SecretCameraMaker\0", 80, "latin1");
  return Buffer.concat([Buffer.from("Exif\0\0", "latin1"), tiff]);
}

const JPEG_IMAGE_BLOCKS = Buffer.concat([
  segment(0xdb, Buffer.alloc(65, 7)), // DQT
  segment(0xc0, Buffer.from([8, 0, 16, 0, 16, 3, 1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1])), // SOF0
  segment(0xc4, Buffer.alloc(20, 3)), // DHT
  segment(0xda, Buffer.from([3, 1, 0, 2, 0x11, 3, 0x11, 0, 0x3f, 0])), // SOS
  // Dados comprimidos com FF escapado (FF 00) e marcador de reinício (FF D0).
  Buffer.from([0x12, 0xff, 0x00, 0x34, 0xff, 0xd0, 0x56, 0xff, 0x00, 0x78]),
  segment(0xc4, Buffer.alloc(12, 9)), // DHT entre dois scans
  segment(0xda, Buffer.from([1, 1, 0, 0, 0x3f, 0])), // segundo SOS
  Buffer.from([0x9a, 0xbc, 0xff, 0x00, 0xde]),
]);

interface JpegOptions {
  orientation?: number;
  gps?: boolean;
  exif?: boolean;
  /** Blocos a mais, colocados logo antes dos blocos da imagem. */
  beforeImage?: Buffer[];
  /** Conteúdo do bloco APP14 (padrão: 13 bytes, "Adobe" e as opções). */
  adobe?: Buffer;
}

const ADOBE_PAYLOAD = Buffer.from("Adobe\0\x64\x80\0\0\0\0\0", "latin1");

function buildJpeg(options: JpegOptions = {}): Buffer {
  const { orientation = 1, gps = false, exif = true, beforeImage = [], adobe = ADOBE_PAYLOAD } = options;
  const parts: Buffer[] = [Buffer.from([0xff, 0xd8])];
  // JFIF com miniatura 2x2 embutida (12 bytes de pixels).
  parts.push(segment(0xe0, Buffer.concat([Buffer.from("JFIF\0\x01\x02\x01\0\x48\0\x48\x02\x02", "latin1"), Buffer.alloc(12, 1)])));
  if (exif) parts.push(segment(0xe1, exifPayload({ orientation, gps })));
  parts.push(segment(0xe1, Buffer.from("http://ns.adobe.com/xap/1.0/\0<x:xmpmeta>XMP-SECRETO</x:xmpmeta>", "latin1")));
  parts.push(segment(0xed, Buffer.from("Photoshop 3.0\0" + "IPTC-SECRETO", "latin1")));
  parts.push(segment(0xfe, Buffer.from("COMENTARIO-SECRETO", "latin1")));
  parts.push(segment(0xe2, Buffer.concat([Buffer.from("ICC_PROFILE\0\x01\x01", "latin1"), Buffer.alloc(40, 5)])));
  parts.push(segment(0xe2, Buffer.concat([Buffer.from("MPF\0", "latin1"), Buffer.alloc(30, 6)])));
  parts.push(segment(0xee, adobe));
  parts.push(...beforeImage);
  parts.push(JPEG_IMAGE_BLOCKS);
  parts.push(Buffer.from([0xff, 0xd9]));
  parts.push(Buffer.from("TRAILING-SECRETO", "latin1")); // foto extra depois do fim, como no MPF
  return Buffer.concat(parts);
}

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(bytes: Buffer): number {
  let c = 0xffffffff;
  for (const byte of bytes) c = CRC_TABLE[(c ^ byte) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type: string, data: Buffer): Buffer {
  const body = Buffer.concat([Buffer.from(type, "latin1"), data]);
  const out = Buffer.alloc(12 + data.length);
  out.writeUInt32BE(data.length, 0);
  body.copy(out, 4);
  out.writeUInt32BE(crc32(body), 8 + data.length);
  return out;
}

const PNG_IDAT_DATA = Buffer.from([0x78, 0x9c, 0x63, 0x60, 0x00, 0x00, 0x00, 0x02, 0x00, 0x01]);

function buildPng(options: { exif?: Buffer; idat?: boolean } = {}): Buffer {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(1, 0);
  ihdr.writeUInt32BE(1, 4);
  ihdr[8] = 8; // 8 bits
  ihdr[9] = 0; // tons de cinza
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    pngChunk("IHDR", ihdr),
    pngChunk("sRGB", Buffer.from([0])),
    pngChunk("pHYs", Buffer.alloc(9, 1)),
    pngChunk("tEXt", Buffer.from("Author\0AUTOR-SECRETO", "latin1")),
    pngChunk("iTXt", Buffer.from("XML:com.adobe.xmp\0\0\0\0\0XMP-SECRETO", "latin1")),
    pngChunk("tIME", Buffer.alloc(7, 2)),
    pngChunk("eXIf", options.exif ?? exifPayload({ orientation: 1, gps: true }).subarray(6)),
    options.idat === false ? Buffer.alloc(0) : pngChunk("IDAT", PNG_IDAT_DATA),
    pngChunk("IEND", Buffer.alloc(0)),
    Buffer.from("TRAILING-SECRETO", "latin1"),
  ]);
}

function webpChunk(type: string, data: Buffer): Buffer {
  const header = Buffer.alloc(8);
  header.write(type, 0, "latin1");
  header.writeUInt32LE(data.length, 4);
  return Buffer.concat([header, data, data.length % 2 ? Buffer.alloc(1) : Buffer.alloc(0)]);
}

const WEBP_IMAGE_DATA = Buffer.from("VP8L-dados-da-imagem-com-tamanho-impar", "latin1"); // 37 bytes

function buildWebp(options: { exif?: Buffer } = {}): Buffer {
  const vp8x = Buffer.from([0x0c, 0, 0, 0, 15, 0, 0, 15, 0, 0]); // opções: EXIF e XMP; tela 16x16
  const body = Buffer.concat([
    Buffer.from("WEBP", "latin1"),
    webpChunk("VP8X", vp8x),
    webpChunk("VP8L", WEBP_IMAGE_DATA),
    webpChunk("EXIF", options.exif ?? exifPayload({ orientation: 1, gps: true })),
    webpChunk("XMP ", Buffer.from("<x:xmpmeta>XMP-SECRETO</x:xmpmeta>", "latin1")),
  ]);
  const header = Buffer.alloc(8);
  header.write("RIFF", 0, "latin1");
  header.writeUInt32LE(body.length, 4);
  return Buffer.concat([header, body]);
}

/** WebP montado bloco a bloco, sem os blocos de metadados do buildWebp. */
function riffWebp(...chunks: Buffer[]): Buffer {
  const body = Buffer.concat([Buffer.from("WEBP", "latin1"), ...chunks]);
  const header = Buffer.alloc(8);
  header.write("RIFF", 0, "latin1");
  header.writeUInt32LE(body.length, 4);
  return Buffer.concat([header, body]);
}

// ---------------------------------------------------------------------------
// Leitura da estrutura dos arquivos gravados.
// ---------------------------------------------------------------------------

/** Marcadores de um JPEG, na ordem, até o fim (os dados comprimidos não entram). */
function jpegSegments(bytes: Buffer): { marker: number; bytes: Buffer }[] {
  const found: { marker: number; bytes: Buffer }[] = [];
  let offset = 2;
  while (offset + 2 <= bytes.length) {
    const marker = bytes[offset + 1];
    if (marker === 0xd9) {
      found.push({ marker, bytes: bytes.subarray(offset, offset + 2) });
      break;
    }
    const end = offset + 2 + bytes.readUInt16BE(offset + 2);
    found.push({ marker, bytes: bytes.subarray(offset, end) });
    offset = end;
    if (marker === 0xda) {
      while (offset + 1 < bytes.length && !(bytes[offset] === 0xff && bytes[offset + 1] !== 0x00 && !(bytes[offset + 1] >= 0xd0 && bytes[offset + 1] <= 0xd7))) {
        offset += 1;
      }
    }
  }
  return found;
}

function pngChunkTypes(bytes: Buffer): string[] {
  const types: string[] = [];
  let offset = 8;
  while (offset + 12 <= bytes.length) {
    types.push(bytes.toString("latin1", offset + 4, offset + 8));
    offset += 12 + bytes.readUInt32BE(offset);
  }
  return types;
}

function webpChunkTypes(bytes: Buffer): string[] {
  const types: string[] = [];
  let offset = 12;
  while (offset + 8 <= bytes.length) {
    types.push(bytes.toString("latin1", offset, offset + 4));
    const size = bytes.readUInt32LE(offset + 4);
    offset += 8 + size + (size % 2);
  }
  return types;
}

function assertNoSecrets(bytes: Buffer): void {
  const text = bytes.toString("latin1");
  for (const secret of SECRET_TEXTS) {
    assert.ok(!text.includes(secret), `o arquivo gravado ainda contém "${secret}"`);
  }
}

// ---------------------------------------------------------------------------
// Drive falso e execução do script.
// ---------------------------------------------------------------------------

interface FakeFile {
  id: string;
  name: string;
  mimeType: string;
  body?: Buffer;
  /** Valor do campo size na listagem; por padrão, o tamanho real. */
  listedSize?: number;
  /** Corpo gerado sob demanda, com este tamanho total, para simular arquivos enormes. */
  streamBytes?: number;
  /** Se verdadeiro, o Content-Length do corpo gerado é informado. */
  declareLength?: boolean;
}

interface FakeDrive {
  base: string;
  requests: string[];
  mediaRequests: string[];
  /** Quanto foi enviado de cada corpo gerado e se o cliente fechou a conexão antes do fim. */
  streams: { sent: number; clientClosedEarly: boolean }[];
  close(): Promise<void>;
}

async function startFakeDrive(files: FakeFile[]): Promise<FakeDrive> {
  const drive: FakeDrive = { base: "", requests: [], mediaRequests: [], streams: [], close: async () => {} };
  const pending: Promise<void>[] = [];

  const sendJson = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "Content-Type": "application/json" });
    res.end(JSON.stringify(body));
  };

  const streamBig = async (res: ServerResponse, file: FakeFile) => {
    const total = file.streamBytes ?? 0;
    res.writeHead(200, {
      "Content-Type": file.mimeType,
      ...(file.declareLength ? { "Content-Length": String(total) } : {}),
    });
    const record = { sent: 0, clientClosedEarly: false };
    drive.streams.push(record);
    let closed = false;
    let wake: (() => void) | null = null;
    const wakeUp = () => wake?.();
    res.on("drain", wakeUp);
    res.on("close", () => {
      closed = true;
      wakeUp();
    });
    const chunk = Buffer.alloc(64 * 1024, 0x41);
    while (record.sent < total && !closed) {
      if (!res.write(chunk)) {
        await new Promise<void>((resolve) => {
          wake = resolve;
        });
      }
      record.sent += chunk.length;
    }
    record.clientClosedEarly = closed && record.sent < total;
    res.end();
  };

  const handler = (req: IncomingMessage, res: ServerResponse) => {
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    drive.requests.push(`${req.method} ${url.pathname}${url.search}`);
    if (req.headers.authorization !== `Bearer ${TOKEN}`) {
      sendJson(res, 401, { error: { message: "token inválido" } });
      return;
    }
    if (url.pathname === `/drive/v3/files/${FOLDER_ID}`) {
      sendJson(res, 200, { id: FOLDER_ID, name: "Fotos_Site", mimeType: "application/vnd.google-apps.folder" });
      return;
    }
    if (url.pathname === "/drive/v3/files") {
      sendJson(res, 200, {
        files: files.map((file) => ({
          id: file.id,
          name: file.name,
          mimeType: file.mimeType,
          modifiedTime: "2026-12-01T10:00:00Z",
          size: String(file.listedSize ?? file.body?.length ?? 0),
          md5Checksum: file.body ? createHash("md5").update(file.body).digest("hex") : undefined,
        })),
      });
      return;
    }
    const media = url.pathname.match(/^\/drive\/v3\/files\/([^/]+)$/);
    const file = media ? files.find((candidate) => candidate.id === decodeURIComponent(media[1])) : undefined;
    if (file && url.searchParams.get("alt") === "media") {
      drive.mediaRequests.push(file.id);
      if (file.streamBytes !== undefined) {
        pending.push(streamBig(res, file));
        return;
      }
      res.writeHead(200, { "Content-Type": file.mimeType });
      res.end(file.body);
      return;
    }
    sendJson(res, 404, { error: { message: "não encontrado" } });
  };

  const server: Server = createServer(handler);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  drive.base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  drive.close = async () => {
    await Promise.allSettled(pending);
    server.closeAllConnections();
    await new Promise<void>((resolve) => server.close(() => resolve()));
  };
  return drive;
}

interface SlotFixture {
  slotCode: string;
  targetPath: string;
  /** Conteúdo que já está no repositório. */
  initial?: Buffer;
}

interface RunResult {
  code: number | null;
  stdout: string;
  stderr: string;
}

interface Project {
  root: string;
  read(relativePath: string): Promise<Buffer>;
  run(options?: { env?: Record<string, string>; args?: string[] }): Promise<RunResult>;
}

const created: string[] = [];

async function makeProject(slots: SlotFixture[]): Promise<Project> {
  const root = await mkdtemp(path.join(tmpdir(), "sync-fotos-"));
  created.push(root);
  await mkdir(path.join(root, "scripts"), { recursive: true });
  await mkdir(path.join(root, "config"), { recursive: true });
  await writeFile(path.join(root, "package.json"), '{"type":"module"}\n');
  await writeFile(path.join(root, "scripts", "sync-drive-photos.ts"), await readFile(SCRIPT_SOURCE));
  const media = slots.map((slot) => ({
    slotCode: slot.slotCode,
    src: `/${slot.targetPath.replace(/^public\//, "")}`,
    targetPath: slot.targetPath,
  }));
  await writeFile(path.join(root, "config", "media.ts"), `export const MEDIA_SLOTS = ${JSON.stringify(media)};\n`);
  for (const slot of slots) {
    if (!slot.initial) continue;
    await mkdir(path.dirname(path.join(root, slot.targetPath)), { recursive: true });
    await writeFile(path.join(root, slot.targetPath), slot.initial);
  }

  return {
    root,
    read: (relativePath) => readFile(path.join(root, relativePath)),
    run: ({ env = {}, args = [] } = {}) =>
      new Promise((resolve) => {
        execFile(
          process.execPath,
          [
            "--experimental-strip-types",
            "--disable-warning=ExperimentalWarning",
            "--disable-warning=MODULE_TYPELESS_PACKAGE_JSON",
            path.join(root, "scripts", "sync-drive-photos.ts"),
            ...args,
          ],
          {
            // Ambiente fechado: nada de credencial real do Google herdada do shell.
            env: {
              PATH: process.env.PATH ?? "",
              NODE_ENV: "test",
              DRIVE_FOTOS_SITE_FOLDER_IDS: FOLDER_ID,
              GOOGLE_OAUTH_ACCESS_TOKEN: TOKEN,
              DRIVE_SYNC_STRICT: "1",
              ...env,
            },
            encoding: "utf8",
            timeout: 30_000,
          },
          (error, stdout, stderr) => {
            const code = error ? (typeof error.code === "number" ? error.code : 1) : 0;
            resolve({ code, stdout, stderr });
          },
        );
      }),
  };
}

const OLD_CONTENT = Buffer.from("ARQUIVO-ANTIGO-DO-REPOSITORIO");
const HERO = { slotCode: "HERO_01", targetPath: "public/images/galeria/hero.jpg" };
const driveHero = (body: Buffer, extra: Partial<FakeFile> = {}): FakeFile => ({
  id: "arquivo-hero",
  name: "HERO_01 - aula de sábado.jpg",
  mimeType: "image/jpeg",
  body,
  ...extra,
});

let drives: FakeDrive[] = [];
async function withDrive(files: FakeFile[]): Promise<FakeDrive> {
  const drive = await startFakeDrive(files);
  drives.push(drive);
  return drive;
}

after(async () => {
  await Promise.all(drives.map((drive) => drive.close()));
  await Promise.all(created.map((dir) => rm(dir, { recursive: true, force: true })));
});

// ---------------------------------------------------------------------------
// Testes
// ---------------------------------------------------------------------------

describe("regravação sem metadados", () => {
  it("JPEG: tira EXIF, GPS, XMP, IPTC, comentário, miniatura e o que vem depois do fim, sem tocar nos dados da imagem", async () => {
    const original = buildJpeg({ orientation: 1, gps: true });
    assert.ok(original.toString("latin1").includes("SecretCameraMaker"), "a fixture precisa ter o EXIF");
    const drive = await withDrive([driveHero(original)]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.match(result.stdout, /HERO_01: atualizada/);
    assert.match(result.stdout, /metadados removidos \(incluía localização GPS\)/);

    const saved = await project.read(HERO.targetPath);
    assertNoSecrets(saved);
    const markers = jpegSegments(saved).map((item) => item.marker);
    assert.deepEqual(
      markers,
      [0xe0, 0xe2, 0xee, 0xdb, 0xc0, 0xc4, 0xda, 0xc4, 0xda, 0xd9],
      "ficam só o JFIF, o perfil de cor, o bloco Adobe e os blocos da imagem",
    );
    const jfif = jpegSegments(saved)[0].bytes;
    assert.equal(jfif.length, 18);
    assert.deepEqual([jfif[16], jfif[17]], [0, 0], "o JFIF fica sem miniatura");
    // Do primeiro DQT até o EOI, o arquivo é idêntico ao original: os pixels não foram recodificados.
    const imageStart = original.indexOf(Buffer.from([0xff, 0xdb]));
    const savedImageStart = saved.indexOf(Buffer.from([0xff, 0xdb]));
    assert.ok(saved.subarray(savedImageStart).equals(original.subarray(imageStart, original.length - "TRAILING-SECRETO".length)));
  });

  it("JPEG girado: mantém só a orientação, para a foto não aparecer deitada", async () => {
    const drive = await withDrive([driveHero(buildJpeg({ orientation: 6, gps: true }))]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);

    const saved = await project.read(HERO.targetPath);
    assertNoSecrets(saved);
    const exifSegments = jpegSegments(saved).filter((item) => item.marker === 0xe1);
    assert.equal(exifSegments.length, 1);
    const exif = exifSegments[0].bytes;
    assert.equal(exif.length, 36, "EXIF mínimo, sem fabricante nem GPS");
    assert.equal(exif.toString("latin1", 4, 10), "Exif\0\0");
    assert.equal(exif.readUInt16BE(18), 1, "uma única entrada no IFD0");
    assert.equal(exif.readUInt16BE(20), 0x0112);
    assert.equal(exif.readUInt16BE(28), 6);
  });

  it("JPEG sem rotação: não deixa nenhum bloco EXIF", async () => {
    const drive = await withDrive([driveHero(buildJpeg({ orientation: 1 }))]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    const markers = jpegSegments(await project.read(HERO.targetPath)).map((item) => item.marker);
    assert.ok(!markers.includes(0xe1));
  });

  it("JPEG com localização GPS deixa de ser recusado: é aceito com a localização removida", async () => {
    const drive = await withDrive([driveHero(buildJpeg({ orientation: 1, gps: true }))]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.ok(!(await project.read(HERO.targetPath)).equals(OLD_CONTENT));
  });

  it("PNG: tira texto, XMP, EXIF, data e dados depois do IEND, e mantém a imagem e a cor", async () => {
    const drive = await withDrive([
      { id: "arquivo-png", name: "LOGO_01.png", mimeType: "image/png", body: buildPng() },
    ]);
    const target = "public/images/logo.png";
    const project = await makeProject([{ slotCode: "LOGO_01", targetPath: target, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);

    const saved = await project.read(target);
    assertNoSecrets(saved);
    assert.deepEqual(pngChunkTypes(saved), ["IHDR", "sRGB", "IDAT", "IEND"]);
    assert.ok(saved.includes(PNG_IDAT_DATA));
  });

  it("WebP: tira EXIF e XMP, refaz o cabeçalho VP8X e o tamanho do RIFF", async () => {
    const drive = await withDrive([
      { id: "arquivo-webp", name: "FOTO_01.webp", mimeType: "image/webp", body: buildWebp() },
    ]);
    const target = "public/images/foto.webp";
    const project = await makeProject([{ slotCode: "FOTO_01", targetPath: target, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);

    const saved = await project.read(target);
    assertNoSecrets(saved);
    assert.deepEqual(webpChunkTypes(saved), ["VP8X", "VP8L"]);
    assert.equal(saved.readUInt32LE(4), saved.length - 8, "tamanho do RIFF confere com o arquivo");
    assert.equal(saved[20] & 0x0c, 0, "o VP8X não anuncia mais EXIF nem XMP");
    assert.ok(saved.includes(WEBP_IMAGE_DATA));
  });

  it("JPEG: marcadores reservados e de extensão saem com o conteúdo; só os blocos de codificação conhecidos ficam", async () => {
    const reserved = [0x02, 0x4f, 0xbf, 0xc8, 0xde, 0xdf, 0xf0, 0xf7, 0xfd].map((marker) =>
      segment(marker, Buffer.from("RESERVADO-SECRETO", "latin1")),
    );
    const known = [segment(0xdd, Buffer.from([0, 4])), segment(0xcc, Buffer.from([0, 1])), segment(0xdc, Buffer.from([0, 16]))];
    const original = buildJpeg({ beforeImage: [...reserved, ...known] });
    assert.ok(original.toString("latin1").includes("RESERVADO-SECRETO"), "a fixture precisa ter os blocos reservados");
    const drive = await withDrive([driveHero(original)]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);

    const saved = await project.read(HERO.targetPath);
    assertNoSecrets(saved);
    assert.deepEqual(
      jpegSegments(saved).map((item) => item.marker),
      [0xe0, 0xe2, 0xee, 0xdd, 0xcc, 0xdc, 0xdb, 0xc0, 0xc4, 0xda, 0xc4, 0xda, 0xd9],
      "DRI, DAC e DNL ficam; os reservados (0x02..0xBF, JPG, DHP, EXP, JPGn) saem",
    );
  });

  it("JPEG: o bloco Adobe fica só com os 12 bytes do formato, e um Adobe curto demais sai inteiro", async () => {
    const standard = Buffer.from("Adobe\0\x64\x80\0\0\0\0", "latin1"); // 12 bytes
    assert.equal(standard.length, 12);
    const padded = Buffer.concat([standard, Buffer.from("ADOBE-EXTRA-SECRETO", "latin1")]);
    const drive = await withDrive([driveHero(buildJpeg({ adobe: padded }))]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    assert.equal((await project.run({ env: { DRIVE_API_BASE: drive.base } })).code, 0);
    const saved = await project.read(HERO.targetPath);
    assertNoSecrets(saved);
    const adobe = jpegSegments(saved).filter((item) => item.marker === 0xee);
    assert.equal(adobe.length, 1);
    assert.equal(adobe[0].bytes.length, 16, "marcador, tamanho e 12 bytes");
    assert.equal(adobe[0].bytes.readUInt16BE(2), 14);
    assert.ok(adobe[0].bytes.subarray(4).equals(standard));

    const shortDrive = await withDrive([driveHero(buildJpeg({ adobe: Buffer.from("Adobe\0\x64", "latin1") }))]);
    const shortProject = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    assert.equal((await shortProject.run({ env: { DRIVE_API_BASE: shortDrive.base } })).code, 0);
    const markers = jpegSegments(await shortProject.read(HERO.targetPath)).map((item) => item.marker);
    assert.ok(!markers.includes(0xee), "um APP14 Adobe que não tem os 12 bytes não é copiado");
  });

  it("sem dados de imagem (JPEG sem scan ou sem quadro, PNG sem IDAT, WebP sem VP8/VP8L/ANMF): erro, e o arquivo do repositório fica", async () => {
    const soi = Buffer.from([0xff, 0xd8]);
    const eoi = Buffer.from([0xff, 0xd9]);
    const sof = segment(0xc0, Buffer.from([8, 0, 16, 0, 16, 3, 1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1]));
    const sos = segment(0xda, Buffer.from([3, 1, 0, 2, 0x11, 3, 0x11, 0, 0x3f, 0]));
    const dqt = segment(0xdb, Buffer.alloc(65, 7));
    const vp8x = (size: number): Buffer => webpChunk("VP8X", Buffer.alloc(size));
    const vp8xOk = webpChunk("VP8X", Buffer.from([0, 0, 0, 0, 15, 0, 0, 15, 0, 0]));
    const files: FakeFile[] = [
      { id: "j1", name: "HERO_01.jpg", mimeType: "image/jpeg", body: Buffer.concat([soi, dqt, sof, eoi]) },
      { id: "j2", name: "HERO_02.jpg", mimeType: "image/jpeg", body: Buffer.concat([soi, dqt, sos, Buffer.from([1, 2, 3]), eoi]) },
      { id: "p1", name: "LOGO_01.png", mimeType: "image/png", body: buildPng({ idat: false }) },
      { id: "w1", name: "FOTO_01.webp", mimeType: "image/webp", body: riffWebp(vp8xOk) },
      { id: "w2", name: "FOTO_02.webp", mimeType: "image/webp", body: riffWebp(vp8xOk, webpChunk("ICCP", Buffer.alloc(8, 1)), webpChunk("EXIF", exifPayload({ orientation: 1, gps: true }))) },
      { id: "w3", name: "FOTO_03.webp", mimeType: "image/webp", body: riffWebp(vp8x(0), webpChunk("VP8L", WEBP_IMAGE_DATA)) },
      { id: "w4", name: "FOTO_04.webp", mimeType: "image/webp", body: riffWebp(vp8x(12), webpChunk("VP8L", WEBP_IMAGE_DATA)) },
      { id: "w5", name: "FOTO_05.webp", mimeType: "image/webp", body: riffWebp(vp8x(11), webpChunk("VP8L", WEBP_IMAGE_DATA)) },
    ];
    const slots: SlotFixture[] = [
      { slotCode: "HERO_01", targetPath: "public/hero-1.jpg", initial: OLD_CONTENT },
      { slotCode: "HERO_02", targetPath: "public/hero-2.jpg", initial: OLD_CONTENT },
      { slotCode: "LOGO_01", targetPath: "public/logo.png", initial: OLD_CONTENT },
      ...[1, 2, 3, 4, 5].map((n) => ({ slotCode: `FOTO_0${n}`, targetPath: `public/foto-${n}.webp`, initial: OLD_CONTENT })),
    ];
    const drive = await withDrive(files);
    const project = await makeProject(slots);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 1, result.stdout + result.stderr);
    assert.match(result.stderr, /HERO_01: .*JPEG malformado \(sem dados de imagem/);
    assert.match(result.stderr, /HERO_02: .*JPEG malformado \(sem dados de imagem/);
    assert.match(result.stderr, /LOGO_01: .*PNG malformado \(sem dados de imagem/);
    assert.match(result.stderr, /FOTO_01: .*WebP malformado \(sem dados de imagem/);
    assert.match(result.stderr, /FOTO_02: .*WebP malformado \(sem dados de imagem/);
    assert.match(result.stderr, /FOTO_03: .*WebP malformado \(bloco VP8X com tamanho 0/);
    assert.match(result.stderr, /FOTO_04: .*WebP malformado \(bloco VP8X com tamanho 12/);
    assert.match(result.stderr, /FOTO_05: .*WebP malformado \(bloco VP8X com tamanho 11/);
    assert.match(result.stderr, /8 espaço\(s\) com erro/);
    for (const slot of slots) {
      assert.ok((await project.read(slot.targetPath)).equals(OLD_CONTENT), `${slot.slotCode} não pode mudar`);
    }
  });

  it("WebP com animação (VP8X, ANIM, ANMF) ou só com VP8 ou VP8L continua aceito", async () => {
    const vp8xAnimated = webpChunk("VP8X", Buffer.from([0x02 | 0x0c, 0, 0, 0, 15, 0, 0, 15, 0, 0]));
    const files: FakeFile[] = [
      {
        id: "anim",
        name: "FOTO_01.webp",
        mimeType: "image/webp",
        body: riffWebp(
          vp8xAnimated,
          webpChunk("ANIM", Buffer.alloc(6, 0)),
          webpChunk("ANMF", Buffer.concat([Buffer.alloc(16, 0), webpChunk("VP8L", WEBP_IMAGE_DATA)])),
          webpChunk("EXIF", exifPayload({ orientation: 1, gps: true })),
        ),
      },
      { id: "lossy", name: "FOTO_02.webp", mimeType: "image/webp", body: riffWebp(webpChunk("VP8 ", Buffer.alloc(20, 4))) },
      { id: "lossless", name: "FOTO_03.webp", mimeType: "image/webp", body: riffWebp(webpChunk("VP8L", WEBP_IMAGE_DATA)) },
    ];
    const slots: SlotFixture[] = [1, 2, 3].map((n) => ({ slotCode: `FOTO_0${n}`, targetPath: `public/foto-${n}.webp`, initial: OLD_CONTENT }));
    const drive = await withDrive(files);
    const project = await makeProject(slots);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    const animated = await project.read("public/foto-1.webp");
    assertNoSecrets(animated);
    assert.deepEqual(webpChunkTypes(animated), ["VP8X", "ANIM", "ANMF"]);
    assert.equal(animated[20] & 0x0c, 0, "o VP8X não anuncia mais EXIF nem XMP");
    assert.equal(animated[20] & 0x02, 0x02, "mas continua anunciando a animação");
    assert.deepEqual(webpChunkTypes(await project.read("public/foto-2.webp")), ["VP8 "]);
    assert.deepEqual(webpChunkTypes(await project.read("public/foto-3.webp")), ["VP8L"]);
  });

  it("PNG e WebP com orientação EXIF diferente de 1 são recusados e o arquivo do repositório fica", async () => {
    const rotated = exifPayload({ orientation: 6, gps: false });
    const drive = await withDrive([
      { id: "arquivo-png", name: "LOGO_01.png", mimeType: "image/png", body: buildPng({ exif: rotated.subarray(6) }) },
      { id: "arquivo-webp", name: "FOTO_01.webp", mimeType: "image/webp", body: buildWebp({ exif: rotated }) },
    ]);
    const project = await makeProject([
      { slotCode: "LOGO_01", targetPath: "public/logo.png", initial: OLD_CONTENT },
      { slotCode: "FOTO_01", targetPath: "public/foto.webp", initial: OLD_CONTENT },
    ]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 1);
    // Cada formato tem de ser recusado pelo próprio motivo, não só um deles.
    assert.match(result.stderr, /LOGO_01: "LOGO_01\.png": PNG com orientação EXIF 6/);
    assert.match(result.stderr, /FOTO_01: "FOTO_01\.webp": WebP com orientação EXIF 6/);
    assert.match(result.stderr, /2 espaço\(s\) com erro/);
    assert.ok((await project.read("public/logo.png")).equals(OLD_CONTENT));
    assert.ok((await project.read("public/foto.webp")).equals(OLD_CONTENT));
  });

  it("estrutura quebrada ou arquivo que não é imagem: erro, e o arquivo do repositório fica", async () => {
    const truncated = buildJpeg().subarray(0, 60);
    const drive = await withDrive([
      driveHero(truncated),
      { id: "arquivo-png", name: "LOGO_01.png", mimeType: "image/png", body: Buffer.from("isto não é um PNG, só texto") },
    ]);
    const project = await makeProject([
      { ...HERO, initial: OLD_CONTENT },
      { slotCode: "LOGO_01", targetPath: "public/logo.png", initial: OLD_CONTENT },
    ]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 1);
    assert.match(result.stderr, /JPEG malformado/);
    assert.match(result.stderr, /não é um image\/png válido/);
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));
    assert.ok((await project.read("public/logo.png")).equals(OLD_CONTENT));
  });

  it("segunda execução: a foto já regravada vale como publicada, mesmo com o md5 do Drive diferente", async () => {
    const drive = await withDrive([driveHero(buildJpeg({ orientation: 1, gps: true }))]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    const env = { DRIVE_API_BASE: drive.base };

    assert.equal((await project.run({ env })).code, 0);
    const first = await project.read(HERO.targetPath);
    const second = await project.run({ env });
    assert.equal(second.code, 0, second.stdout + second.stderr);
    assert.match(second.stdout, /HERO_01: sem mudança/);
    assert.ok((await project.read(HERO.targetPath)).equals(first));
  });

  it("arquivo do repositório igual ao do Drive, mas com metadados: não baixa de novo e regrava sem os metadados", async () => {
    const original = buildJpeg({ orientation: 1, gps: true });
    const drive = await withDrive([driveHero(original)]);
    const project = await makeProject([{ ...HERO, initial: original }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.deepEqual(drive.mediaRequests, [], "nenhum download foi necessário");
    assertNoSecrets(await project.read(HERO.targetPath));
  });
});

describe("fotos que já estão no repositório", () => {
  it("as fotos de public/images/galeria passam pela regravação sem erro (a validação mais estrita não recusa nenhuma)", async () => {
    const dir = fileURLToPath(new URL("../public/images/galeria/", import.meta.url));
    const photos = (await readdir(dir)).filter((name) => /\.jpe?g$/i.test(name)).sort();
    assert.ok(photos.length > 0, "a pasta public/images/galeria precisa ter fotos JPEG");
    const files: FakeFile[] = [];
    const slots: SlotFixture[] = [];
    for (const [index, name] of photos.entries()) {
      const slotCode = `GAL_${String(index + 1).padStart(2, "0")}`;
      files.push({ id: `foto-${index}`, name: `${slotCode}.jpg`, mimeType: "image/jpeg", body: await readFile(path.join(dir, name)) });
      slots.push({ slotCode, targetPath: `public/galeria/${slotCode}.jpg`, initial: OLD_CONTENT });
    }
    const drive = await withDrive(files);
    const project = await makeProject(slots);

    // --dry-run: regrava na memória e confere tudo, sem gravar nada.
    const result = await project.run({ env: { DRIVE_API_BASE: drive.base }, args: ["--dry-run"] });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.match(result.stdout, new RegExp(`${photos.length} atualizada\\(s\\).* 0 com erro`));
  });
});

describe("limite de 5 MB durante o download", () => {
  it("interrompe o download quando o Drive informa um tamanho pequeno e manda um corpo enorme", async () => {
    const total = 60 * 1024 * 1024;
    const drive = await withDrive([
      driveHero(Buffer.alloc(0), { body: undefined, listedSize: 1000, streamBytes: total }),
    ]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 1);
    assert.match(result.stderr, /passa de 5 MB\. Download interrompido/);
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));

    await drive.close();
    drives = drives.filter((item) => item !== drive);
    assert.equal(drive.streams.length, 1);
    assert.ok(drive.streams[0].clientClosedEarly, "o script tinha de fechar a conexão antes do fim");
    assert.ok(
      drive.streams[0].sent < total / 2,
      `o servidor mandou ${drive.streams[0].sent} bytes; o script devia ter parado perto de ${MAX_BYTES}`,
    );
  });

  it("desiste na hora quando o Content-Length já passa do limite", async () => {
    const total = 60 * 1024 * 1024;
    const drive = await withDrive([
      driveHero(Buffer.alloc(0), { body: undefined, listedSize: 1000, streamBytes: total, declareLength: true }),
    ]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 1);
    assert.match(result.stderr, /passa de 5 MB/);
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));

    await drive.close();
    drives = drives.filter((item) => item !== drive);
    assert.ok(drive.streams[0].clientClosedEarly);
    assert.ok(drive.streams[0].sent < total / 2);
  });

  it("aceita um arquivo logo abaixo do limite", async () => {
    const big = Buffer.concat([buildJpeg({ orientation: 1 }).subarray(0, -2 - "TRAILING-SECRETO".length), Buffer.alloc(MAX_BYTES - 200_000, 0x11), Buffer.from([0xff, 0xd9])]);
    assert.ok(big.length < MAX_BYTES);
    const drive = await withDrive([driveHero(big)]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.ok((await project.read(HERO.targetPath)).length > 4 * 1024 * 1024);
  });
});

describe("DRIVE_API_BASE", () => {
  const recusados = [
    ["o Drive de verdade, escrito por extenso", "https://www.googleapis.com"],
    ["um domínio qualquer", "https://exemplo.invalid"],
    ["um domínio que começa com 127.0.0.1", "http://127.0.0.1.exemplo.invalid:1234"],
    ["um domínio que contém localhost", "http://localhost.exemplo.invalid"],
    ["localhost como usuário de outro servidor", "http://localhost@exemplo.invalid"],
    ["localhost com usuário e senha", "http://usuario:senha@localhost:1234"],
    ["outro protocolo", "ftp://localhost:1234"],
    ["um endereço de rede interna", "http://10.0.0.5:1234"],
    ["texto que não é endereço", "isto-nao-e-um-endereco"],
  ] as const;

  for (const [descricao, valor] of recusados) {
    it(`recusa ${descricao} (${valor}) antes de usar o token`, async () => {
      const drive = await withDrive([driveHero(buildJpeg())]);
      const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

      const result = await project.run({ env: { DRIVE_API_BASE: valor } });
      assert.equal(result.code, 1, result.stdout + result.stderr);
      assert.match(result.stderr, /DRIVE_API_BASE/);
      assert.doesNotMatch(result.stderr, /falha de rede/, "não pode ter tentado a conexão");
      assert.ok(!result.stdout.includes(TOKEN) && !result.stderr.includes(TOKEN));
      assert.deepEqual(drive.requests, []);
      assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));
    });
  }

  it("fora do modo estrito, vira aviso e o deploy segue com as fotos do repositório", async () => {
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    const result = await project.run({ env: { DRIVE_API_BASE: "https://exemplo.invalid", DRIVE_SYNC_STRICT: "0" } });
    assert.equal(result.code, 0);
    assert.match(result.stdout + result.stderr, /DRIVE_API_BASE só aceita localhost/);
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));
  });

  it("aceita [::1]: o erro que sobra é de rede (nada escuta lá), não de recusa", async () => {
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    const result = await project.run({ env: { DRIVE_API_BASE: "http://[::1]:9" } });
    assert.equal(result.code, 1);
    assert.match(result.stderr, /falha de rede/);
    assert.doesNotMatch(result.stderr, /DRIVE_API_BASE só aceita/);
  });

  it("aceita 127.0.0.1 e localhost", async () => {
    const drive = await withDrive([driveHero(buildJpeg())]);
    for (const base of [drive.base, drive.base.replace("127.0.0.1", "localhost")]) {
      const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
      const result = await project.run({ env: { DRIVE_API_BASE: base } });
      assert.equal(result.code, 0, `${base}\n${result.stdout}${result.stderr}`);
    }
  });
});

describe("--dry-run", () => {
  it("baixa, confere e regrava na memória, mostra o que mudaria e não grava nada", async () => {
    const drive = await withDrive([driveHero(buildJpeg({ orientation: 1, gps: true }))]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base }, args: ["--dry-run"] });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.match(result.stdout, /HERO_01: atualizada, seria substituída por "HERO_01 - aula de sábado\.jpg"/);
    assert.match(result.stdout, /metadados removidos \(incluía localização GPS\); sha256 [0-9a-f]{12}; --dry-run, nada gravado/);
    assert.match(result.stdout, /resumo \(--dry-run, nada gravado\)/);
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT), "o arquivo do repositório não pode mudar");
    assert.equal(drive.mediaRequests.length, 1, "a prévia também baixa o arquivo, para conferir o que seria publicado");
  });

  it("a prévia mostra o mesmo resultado que a gravação de verdade (mesmo sha256)", async () => {
    const drive = await withDrive([driveHero(buildJpeg({ orientation: 6, gps: true }))]);
    const env = { DRIVE_API_BASE: drive.base };
    const preview = await (await makeProject([{ ...HERO, initial: OLD_CONTENT }])).run({ env, args: ["--dry-run"] });
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    const real = await project.run({ env });

    const fingerprint = (text: string) => text.match(/sha256 ([0-9a-f]{12})/)?.[1];
    assert.ok(fingerprint(preview.stdout));
    assert.equal(fingerprint(preview.stdout), fingerprint(real.stdout));
    const saved = await project.read(HERO.targetPath);
    assert.equal(createHash("sha256").update(saved).digest("hex").slice(0, 12), fingerprint(real.stdout));
  });

  it("na prévia, uma foto inválida ou grande demais também aparece como erro", async () => {
    const drive = await withDrive([driveHero(Buffer.from("não é imagem"))]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    const result = await project.run({ env: { DRIVE_API_BASE: drive.base }, args: ["--dry-run"] });
    assert.equal(result.code, 1);
    assert.match(result.stderr, /não é um image\/jpeg válido/);
  });

  it("recusa argumento desconhecido (um erro de digitação em --dry-run não pode gravar de verdade)", async () => {
    const drive = await withDrive([driveHero(buildJpeg())]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);

    for (const argument of ["--dryrun", "--dry-run=false", "dry-run", "-n"]) {
      const result = await project.run({ env: { DRIVE_API_BASE: drive.base }, args: [argument] });
      assert.equal(result.code, 2, `${argument}: ${result.stdout}${result.stderr}`);
      assert.match(result.stderr, /argumento desconhecido/);
    }
    assert.deepEqual(drive.requests, [], "nenhuma requisição ao Drive");
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));
  });
});

describe("comportamento que já existia", () => {
  it("sem pastas configuradas, sai com 0 e não altera nada", async () => {
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    const result = await project.run({ env: { DRIVE_SYNC_STRICT: "0", DRIVE_FOTOS_SITE_FOLDER_IDS: "" } });
    assert.equal(result.code, 0);
    assert.match(result.stdout, /DRIVE_FOTOS_SITE_FOLDER_IDS não está definida/);
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));
  });

  it("espaço sem foto no Drive fica com o arquivo do repositório", async () => {
    const drive = await withDrive([]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.match(result.stdout, /HERO_01: mantida/);
    assert.ok((await project.read(HERO.targetPath)).equals(OLD_CONTENT));
  });

  it("foto cujo tipo não bate com a extensão do espaço é ignorada", async () => {
    const drive = await withDrive([driveHero(buildPng(), { mimeType: "image/png" })]);
    const project = await makeProject([{ ...HERO, initial: OLD_CONTENT }]);
    const result = await project.run({ env: { DRIVE_API_BASE: drive.base } });
    assert.equal(result.code, 0, result.stdout + result.stderr);
    assert.match(result.stdout, /HERO_01: mantida/);
    assert.deepEqual(drive.mediaRequests, []);
  });
});
