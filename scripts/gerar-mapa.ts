/**
 * Gera a base do mapa "De onde vêm os alunos":
 *   data/mapa-rj.svg           contornos que o site desenha (components/mapa)
 *   api/app/data/lugares.json  onde fica cada bairro do Rio e cada município
 *
 * Só precisa rodar de novo se a prefeitura criar um bairro ou se o projeto mudar de
 * endereço: node --experimental-strip-types scripts/gerar-mapa.ts
 *
 * As coordenadas são quilômetros a partir do IMPA Tech (x para leste, y para o sul), o que
 * dá a distância em linha reta de cada lugar sem outra conta.
 *
 * Fontes: limites municipais do IBGE (MIT, luizpedone/municipal-brazilian-geodata), bairros
 * do Data.Rio, da Prefeitura do Rio (ODbL, cópia em DATAUNIRIO/Mapas_e_Shapesfiles) e sedes
 * dos municípios (MIT, kelvins/municipios-brasileiros). Os contornos dos bairros derivam do
 * Data.Rio e seguem sob a mesma licença, ODbL.
 */
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { UNIDADE_KM } from "../lib/mapa.ts";

type Ponto = [number, number];
type Lugar = { nome: string; regiao: string; x: number; y: number };
interface Geometria {
  type: string;
  coordinates: unknown;
}
interface Feicao {
  properties: Record<string, string>;
  geometry: Geometria | null;
}

const RAIZ = fileURLToPath(new URL("..", import.meta.url));
const GITHUB = "https://raw.githubusercontent.com";
const IBGE = `${GITHUB}/luizpedone/municipal-brazilian-geodata/master/minified`;
const BAIRROS = `${GITHUB}/DATAUNIRIO/Mapas_e_Shapesfiles/master/rio/Limite_de_Bairros.geojson`;
const SEDES = `${GITHUB}/kelvins/municipios-brasileiros/main/csv/municipios.csv`;

// IMPA Tech, Av. Prof. Pereira Reis, 76.
const CAMPUS = { lat: -22.8975, lon: -43.2015 };
const KM_POR_GRAU = {
  x: 111.32 * Math.cos((CAMPUS.lat * Math.PI) / 180),
  y: 110.57,
};

const BAIXADA = new Set([
  "Belford Roxo", "Duque de Caxias", "Guapimirim", "Itaguaí", "Japeri", "Magé",
  "Mesquita", "Nilópolis", "Nova Iguaçu", "Paracambi", "Queimados",
  "São João de Meriti", "Seropédica",
]);
const LESTE = new Set([
  "Cachoeiras de Macacu", "Itaboraí", "Maricá", "Niterói", "Rio Bonito",
  "São Gonçalo", "Tanguá",
]);

/** Nomes com a grafia usada no formulário de inscrição (data/localidades.ts). */
const NOME_NO_SITE: Record<string, string> = {
  "Freguesia (Ilha)": "Freguesia (Ilha do Governador)",
  "Osvaldo Cruz": "Oswaldo Cruz",
  "Parque Colúmbia": "Parque Columbia",
  "Quintino Bocaiúva": "Quintino Bocaiuva",
  "Turiaçú": "Turiaçu",
};

/** Lugares que muita gente responde e que não estão no arquivo de bairros. */
const OUTROS_LUGARES: Lugar[] = [
  lugar("Barra Olímpica", "zona-sudoeste", -22.9775, -43.3945),
  lugar("Ilha do Governador", "zona-norte", -22.808, -43.208),
];

function lugar(nome: string, regiao: string, lat: number, lon: number): Lugar {
  const [x, y] = emKm([lon, lat]);
  return { nome, regiao, x: arredonda(x), y: arredonda(y) };
}

function arredonda(valor: number): number {
  return Math.round(valor * 10) / 10;
}

function emKm([lon, lat]: Ponto): Ponto {
  return [(lon - CAMPUS.lon) * KM_POR_GRAU.x, (CAMPUS.lat - lat) * KM_POR_GRAU.y];
}

/**
 * Zona de um bairro pela Área de Planejamento (AP). A AP 4 é a Zona Sudoeste desde a lei
 * municipal de setembro de 2025. A AP 2 junta a Zona Sul e a Grande Tijuca, que é Zona Norte.
 */
function zona(bairro: Record<string, string>): string {
  const porArea = {
    "1": "centro", "3": "zona-norte", "4": "zona-sudoeste", "5": "zona-oeste",
  }[bairro.area_plane];
  return porArea ?? (bairro.rp.trim() === "Zona Sul" ? "zona-sul" : "zona-norte");
}

function regiaoDoMunicipio(nome: string): string {
  if (nome === "Rio de Janeiro") return "rio";
  if (BAIXADA.has(nome)) return "baixada";
  return LESTE.has(nome) ? "leste" : "interior";
}

/** Todos os anéis ou linhas de uma geometria. */
function tracos(geometria: Geometria): Ponto[][] {
  const lista = geometria.coordinates as never[];
  switch (geometria.type) {
    case "LineString":
      return [lista];
    case "Polygon":
    case "MultiLineString":
      return lista;
    default:
      return lista.flat() as Ponto[][];
  }
}

/** No arquivo do IBGE as ilhas vêm como buracos do primeiro anel: aqui viram polígonos. */
function projeta(geometria: Geometria): Geometria {
  return {
    type: "MultiPolygon",
    coordinates: tracos(geometria).map((anel) => [anel.map(emKm)]),
  };
}

async function baixa(endereco: string): Promise<string> {
  const resposta = await fetch(endereco);
  if (!resposta.ok) throw new Error(`${endereco}: ${resposta.status}`);
  return (await resposta.text()).replace(/^\uFEFF/, "");
}

async function feicoes(endereco: string): Promise<Feicao[]> {
  return JSON.parse(await baixa(endereco)).features;
}

/** Caminho SVG em números inteiros e relativos, para o arquivo ficar pequeno. */
function caminho(geometrias: Geometria[], fecha: boolean): string {
  let texto = "";
  let atual: Ponto = [0, 0];
  for (const traco of geometrias.flatMap(tracos)) {
    const pontos = traco
      .map(([x, y]): Ponto => [Math.round(x / UNIDADE_KM), Math.round(y / UNIDADE_KM)])
      .filter((p, i, todos) => i === 0 || p[0] !== todos[i - 1][0] || p[1] !== todos[i - 1][1]);
    if (fecha) pontos.pop();
    if (pontos.length < (fecha ? 3 : 2)) continue;
    const inicio = pontos[0];
    pontos.forEach((ponto, i) => {
      const [dx, dy] = [ponto[0] - atual[0], ponto[1] - atual[1]];
      texto += `${i === 0 ? "m" : i === 1 ? "l" : dx < 0 ? "" : " "}${dx}${dy < 0 ? "" : " "}${dy}`;
      atual = ponto;
    });
    if (fecha) {
      texto += "z";
      atual = inicio;
    }
  }
  return texto;
}

const pasta = mkdtempSync(path.join(tmpdir(), "mapa-"));
const arquivo = (nome: string) => path.join(pasta, `${nome}.json`);
const grava = (nome: string, features: unknown[]) =>
  writeFileSync(arquivo(nome), JSON.stringify({ type: "FeatureCollection", features }));
const mapshaper = (...argumentos: string[]) =>
  execFileSync("npx", ["--yes", "mapshaper@0.6.121", ...argumentos], { stdio: "pipe" });

function geometrias(nome: string, filtro: (p: Record<string, string>) => boolean = () => true) {
  const conteudo = JSON.parse(readFileSync(arquivo(nome), "utf8"));
  const lista: Feicao[] =
    conteudo.features ??
    conteudo.geometries.map((geometry: Geometria) => ({ properties: {}, geometry }));
  return lista
    .filter((f) => f.geometry && filtro(f.properties))
    .map((f) => f.geometry as Geometria);
}

try {
  const [bairros, municipios, ...vizinhos] = await Promise.all([
    feicoes(BAIRROS),
    ...["RJ", "SP", "MG", "ES"].map((uf) => feicoes(`${IBGE}/${uf}.min.json`)),
  ]);

  grava("bairros", bairros.map(({ properties, geometry }) => {
    const nome = properties.nome.trim();
    return {
      type: "Feature",
      properties: { nome: NOME_NO_SITE[nome] ?? nome, regiao: zona(properties) },
      geometry: projeta(geometry as Geometria),
    };
  }));
  grava("municipios", municipios.map(({ properties, geometry }) => ({
    type: "Feature",
    properties: { nome: properties.NOME, regiao: regiaoDoMunicipio(properties.NOME) },
    geometry: projeta(geometry as Geometria),
  })));
  grava("vizinhos", vizinhos.flat().map(({ geometry }) => ({
    type: "Feature",
    properties: {},
    geometry: projeta(geometry as Geometria),
  })));

  const simplifica = (nome: string, ...tolerancia: string[]) =>
    mapshaper(arquivo(nome), "snap", "snap-interval=0.02", "-simplify", "dp", ...tolerancia,
      "planar", "keep-shapes", "-clean", "-o", arquivo(`${nome}-s`));
  simplifica("bairros", "interval=0.12");
  // Perto da capital o mapa chega a 18 km de largura; o interior só aparece no estado inteiro.
  simplifica("municipios", "variable", 'interval=regiao == "interior" ? 0.6 : 0.12');
  mapshaper(arquivo("vizinhos"), "snap", "snap-interval=0.05", "-dissolve2",
    "-clip", "bbox=-290,-290,290,130", "-simplify", "dp", "interval=1.5", "planar",
    "-o", arquivo("vizinhos-s"));
  mapshaper(arquivo("bairros-s"), "-innerlines", "-o", arquivo("linhas-bairros"));
  mapshaper(arquivo("bairros-s"), "-dissolve2", "-o", arquivo("rio"));
  // O estado sai sem a capital, que é desenhada por cima com os bairros.
  const semCapital = ["-filter", 'regiao != "rio"'];
  mapshaper(arquivo("municipios-s"), ...semCapital, "-innerlines", "-o", arquivo("linhas-municipios"));
  mapshaper(arquivo("municipios-s"), ...semCapital, "-dissolve2", "-o", arquivo("estado"));
  mapshaper(arquivo("bairros-s"), "-dissolve2", "regiao", "-o", arquivo("zonas"));
  mapshaper(arquivo("municipios-s"), "-dissolve2", "regiao", "-o", arquivo("regioes"));
  mapshaper(arquivo("bairros"), "-points", "inner", "-o", arquivo("pontos"));

  const area = (id: string, origem: string, regiao?: string) =>
    `<path id="${id}" d="${caminho(geometrias(origem, (p) => !regiao || p.regiao === regiao), true)}"/>`;
  // O traço das divisas não engrossa quando o mapa aproxima. Isso não se herda pelo <use>.
  const linhasFinas = (id: string, origem: string) =>
    `<path id="${id}" vector-effect="non-scaling-stroke" d="${caminho(geometrias(origem), false)}"/>`;
  writeFileSync(path.join(RAIZ, "data/mapa-rj.svg"), [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-9100 -12300 21000 15750">',
    "<!-- Gerado por scripts/gerar-mapa.ts. Limites do IBGE e do Data.Rio (ODbL). -->",
    area("vizinhos", "vizinhos-s"),
    area("estado", "estado"),
    ...["baixada", "leste"].map((r) => area(r, "regioes", r)),
    area("rio", "rio"),
    ...["centro", "zona-sul", "zona-norte", "zona-sudoeste", "zona-oeste"].map((r) => area(r, "zonas", r)),
    linhasFinas("divisas-municipios", "linhas-municipios"),
    linhasFinas("divisas-bairros", "linhas-bairros"),
    "</svg>\n",
  ].join("\n"));

  const pontos: (Feicao & { geometry: { coordinates: Ponto } })[] =
    JSON.parse(readFileSync(arquivo("pontos"), "utf8")).features;
  const porNome = (a: Lugar, b: Lugar) => a.nome.localeCompare(b.nome, "pt-BR");
  const lugaresDoRio = [
    ...pontos.map(({ properties, geometry }) => ({
      nome: properties.nome,
      regiao: properties.regiao,
      x: arredonda(geometry.coordinates[0]),
      y: arredonda(geometry.coordinates[1]),
    })),
    ...OUTROS_LUGARES,
  ].sort(porNome);
  // Município: a sede, que é onde a maior parte das pessoas mora, e não o centro do território.
  const sedes = (await baixa(SEDES)).split("\n").map((linha) => linha.split(","));
  const outrosMunicipios = sedes
    .filter((colunas) => colunas[5] === "33" && colunas[1] !== "Rio de Janeiro")
    .map(([, nome, lat, lon]) => lugar(nome, regiaoDoMunicipio(nome), Number(lat), Number(lon)))
    .sort(porNome);
  const linhas = (lista: Lugar[]) => lista.map((l) => `  ${JSON.stringify(l)}`).join(",\n");
  writeFileSync(
    path.join(RAIZ, "api/app/data/lugares.json"),
    `{\n "bairros_do_rio": [\n${linhas(lugaresDoRio)}\n ],\n "municipios": [\n${linhas(outrosMunicipios)}\n ]\n}\n`,
  );
  console.log(`${lugaresDoRio.length} bairros e ${outrosMunicipios.length} municípios.`);
} finally {
  rmSync(pasta, { recursive: true, force: true });
}
