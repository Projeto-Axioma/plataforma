import type { ReactNode } from "react";

/**
 * Uma figura por curso, no desenho da casa: formas chapadas nas cores do
 * projeto, sem sombra e sem gradiente. Cada figura é matemática de verdade do
 * tema (o plano de Fano, o crivo de Eratóstenes, um triângulo ideal no disco
 * de Poincaré), não um ícone genérico.
 * Todas vivem numa caixa de 120 × 120.
 */

const n = (valor: number) => Number(valor.toFixed(1));

/** Liga os pontos de uma função amostrada. */
function curva(
  f: (x: number) => number,
  de: number,
  ate: number,
  passo = 2,
): string {
  const pontos: string[] = [];
  for (let x = de; x <= ate + 0.001; x += passo) {
    pontos.push(`${n(x)},${n(f(x))}`);
  }
  return pontos.join(" ");
}

const grau = Math.PI / 180;
/** Ponto de um círculo; ângulo em graus a partir do alto, sentido horário. */
const noCirculo = (cx: number, cy: number, r: number, angulo: number) =>
  [n(cx + r * Math.sin(angulo * grau)), n(cy - r * Math.cos(angulo * grau))] as const;

// Aritmética modular: os 12 restos em volta do relógio, ligados de 5 em 5.
const RESTOS = Array.from({ length: 12 }, (_, k) => noCirculo(60, 60, 44, k * 30));
const ESTRELA = Array.from({ length: 13 }, (_, k) => RESTOS[(k * 5) % 12].join(","))
  .join(" ");

// Combinatória: triângulo de Pascal, ímpares escuros e pares claros.
const PASCAL: Array<{ x: number; y: number; impar: boolean }> = [];
for (let linha = 0; linha < 6; linha += 1) {
  let valor = 1;
  for (let k = 0; k <= linha; k += 1) {
    PASCAL.push({
      x: n(60 + (k - linha / 2) * 17),
      y: 17 + linha * 17,
      impar: valor % 2 === 1,
    });
    valor = (valor * (linha - k)) / (k + 1);
  }
}

// Teoria dos números: crivo de Eratóstenes de 1 a 30.
const PRIMOS = new Set([2, 3, 5, 7, 11, 13, 17, 19, 23, 29]);
const CRIVO = Array.from({ length: 30 }, (_, i) => ({
  x: 15 + (i % 6) * 18,
  y: 18 + Math.floor(i / 6) * 21,
  primo: PRIMOS.has(i + 1),
}));

// Introdução às provas: indução. Se cada dominó derruba o próximo, o primeiro
// derruba todos. Cada inclinação é a que encosta no vizinho (pivô no canto
// inferior direito), calculada de trás para frente.
const DOMINO = { largura: 9, altura: 46, passo: 19, chao: 88 };
const DOMINOS_COR = [
  "fill-fisica",
  "fill-dados",
  "fill-computacao",
  "fill-primary",
  "fill-secondary",
  "fill-secondary",
];
const DOMINOS_ANGULO = [43.1, 34.9, 24.5, 12.5, 0, 0];
const DOMINOS = DOMINOS_ANGULO.map((angulo, i) => ({
  pivo: 17 + i * DOMINO.passo,
  angulo,
  cor: DOMINOS_COR[i],
}));

// Cálculo com probabilidade: binomial que se aproxima da curva normal.
const BARRAS = [5, 22, 55, 78, 55, 22, 5];

// Passeio aleatório: sobe ou desce um passo a cada jogada.
const PASSOS = [1, 1, -1, 1, -1, -1, -1, 1, 1, 1, -1, 1];
const PASSEIO = PASSOS.reduce<string[]>(
  (pontos, passo, i) => {
    const anterior = Number(pontos[pontos.length - 1].split(",")[1]);
    pontos.push(`${20 + i * 8},${anterior - passo * 10}`);
    return pontos;
  },
  ["12,60"],
).join(" ");

// Sequências: quadrados de lados 1, 1, 2, 3, 5, 8 formam um retângulo 13 × 8;
// a espiral liga quartos de círculo de cada quadrado.
const FIBONACCI = [
  { x: 8, y: 28, lado: 64, cor: "fill-secondary" },
  { x: 72, y: 28, lado: 40, cor: "fill-primary" },
  { x: 88, y: 68, lado: 24, cor: "fill-computacao" },
  { x: 72, y: 76, lado: 16, cor: "fill-dados" },
  { x: 72, y: 68, lado: 8, cor: "fill-fisica" },
  { x: 80, y: 68, lado: 8, cor: "fill-secondary" },
];
const ESPIRAL =
  "M8 92A64 64 0 0 1 72 28A40 40 0 0 1 112 68A24 24 0 0 1 88 92" +
  "A16 16 0 0 1 72 76A8 8 0 0 1 80 68A8 8 0 0 1 88 76";

// Combinatória: pintas de um dado (posições na face, em unidades de 12).
const PINTAS: Record<number, Array<[number, number]>> = {
  2: [[-1, -1], [1, 1]],
  3: [[-1, -1], [0, 0], [1, 1]],
  5: [[-1, -1], [1, -1], [0, 0], [-1, 1], [1, 1]],
};

// Estatística: histograma assimétrico e o boxplot dos mesmos dados.
const HISTOGRAMA = [14, 36, 54, 40, 25, 14, 7];

const eixo = "stroke-secondary";

const FIGURAS: Record<string, ReactNode> = {
  // Reticulado de subgrupos.
  algebra: (
    <>
      <path
        d="M60 18L24 60L60 102L96 60ZM60 18V102"
        className={eixo}
      />
      <circle cx="60" cy="18" r="9" className="fill-secondary" />
      <circle cx="24" cy="60" r="9" className="fill-primary" />
      <circle cx="60" cy="60" r="9" className="fill-dados" />
      <circle cx="96" cy="60" r="9" className="fill-computacao" />
      <circle cx="60" cy="102" r="9" className="fill-fisica" />
    </>
  ),

  // Uma sequência entrando na faixa de largura ε em torno do limite.
  analise: (
    <>
      <rect x="14" y="40" width="98" height="24" className="fill-alternative" />
      <path d="M14 52H112" strokeDasharray="5 5" className={eixo} />
      <path d="M14 12V104H112" className={eixo} />
      {[
        [24, 92],
        [36, 22],
        [48, 74],
        [60, 36],
        [72, 60],
        [84, 47],
        [96, 55],
        [108, 51],
      ].map(([x, y]) => (
        <circle key={x} cx={x} cy={y} r="4.5" className="fill-fisica" />
      ))}
    </>
  ),

  // Barras de uma binomial sob a curva normal: o teorema central do limite.
  "calculo-com-probabilidade": (
    <>
      {BARRAS.map((altura, i) => (
        <rect
          key={i}
          x={15 + i * 13}
          y={100 - altura}
          width="12"
          height={altura}
          className="fill-alternative"
        />
      ))}
      <path
        d="M8 99C34 99 40 20 60 20S86 99 112 99"
        strokeWidth="4"
        className="stroke-primary"
      />
      <path d="M8 100H112" className={eixo} />
    </>
  ),

  "aritmetica-modular": (
    <>
      <polyline points={ESTRELA} className="stroke-primary" />
      {RESTOS.map(([x, y], k) => (
        <circle
          key={k}
          cx={x}
          cy={y}
          r="5"
          className={k === 0 ? "fill-fisica" : "fill-secondary"}
        />
      ))}
    </>
  ),

  // Dois dados lançados: 5 e 3, entre os 36 resultados possíveis.
  combinatoria: (
    <>
      <g transform="rotate(-12 38 76)">
        <rect x="14" y="52" width="48" height="48" rx="10" className="fill-secondary" />
        {PINTAS[5].map(([dx, dy]) => (
          <circle key={`${dx}${dy}`} cx={38 + dx * 12} cy={76 + dy * 12} r="4.5" className="fill-alternative" />
        ))}
      </g>
      <g transform="rotate(12 82 44)">
        <rect x="58" y="20" width="48" height="48" rx="10" className="fill-dados" />
        {PINTAS[3].map(([dx, dy]) => (
          <circle key={`${dx}${dy}`} cx={82 + dx * 12} cy={44 + dy * 12} r="4.5" className="fill-secondary" />
        ))}
      </g>
    </>
  ),

  // Um polinômio de grau 3 e suas três raízes.
  "corpos-e-polinomios": (
    <>
      <path d="M8 60H112" className={eixo} />
      <polyline
        points={curva((x) => 60 - 0.001 * (x - 28) * (x - 60) * (x - 92), 16, 104)}
        strokeWidth="4"
        className="stroke-primary"
      />
      {[28, 60, 92].map((x) => (
        <circle key={x} cx={x} cy="60" r="5.5" className="fill-fisica" />
      ))}
    </>
  ),

  // A reta tangente num ponto da curva.
  diferenciabilidade: (
    <>
      <path d="M12 10V104H112" className={eixo} />
      <polyline
        points={curva((x) => 100 - 0.0085 * (x - 10) ** 2, 12, 110)}
        strokeWidth="4"
        className="stroke-secondary"
      />
      <path d="M36 101.9L104 37.1" strokeWidth="4" className="stroke-fisica" />
      <circle cx="66" cy="73.3" r="5.5" className="fill-fisica" />
    </>
  ),

  // Histograma assimétrico e, embaixo, o boxplot dos mesmos dados.
  estatistica: (
    <>
      {HISTOGRAMA.map((altura, i) => (
        <rect
          key={i}
          x={12 + i * 14}
          y={74 - altura}
          width="12"
          height={altura}
          className="fill-primary"
        />
      ))}
      <path d="M8 76H112" className={eixo} />
      <path d="M14 98H38M68 98H96M14 91V105M96 91V105" className={eixo} />
      <rect x="38" y="88" width="30" height="20" className="fill-dados" />
      <path d="M52 88V108" strokeWidth="4" className="stroke-secondary" />
      <circle cx="106" cy="98" r="4.5" className="fill-fisica" />
    </>
  ),

  // Uma elipse, seus focos e a soma constante das distâncias.
  "geometria-analitica": (
    <>
      <ellipse cx="60" cy="60" rx="44" ry="28" className="fill-alternative" />
      <path d="M8 60H112M60 12V108" className={eixo} />
      <ellipse
        cx="60"
        cy="60"
        rx="44"
        ry="28"
        strokeWidth="4"
        className="stroke-primary"
      />
      <path d="M26.1 60L82 35.8L93.9 60" className="stroke-dados" />
      <circle cx="26.1" cy="60" r="4.5" className="fill-fisica" />
      <circle cx="93.9" cy="60" r="4.5" className="fill-fisica" />
    </>
  ),

  // Triângulo equilátero e a circunferência que passa pelos três vértices.
  "geometria-euclidiana": (
    <>
      <path d="M60 18L21.9 84H98.1Z" className="fill-alternative" />
      <circle cx="60" cy="62" r="44" strokeWidth="4" className="stroke-primary" />
      <path d="M60 18L21.9 84H98.1Z" className={eixo} />
      <path d="M60 62L98.1 84" className="stroke-dados" />
      <circle cx="60" cy="62" r="4.5" className="fill-fisica" />
    </>
  ),

  // Triângulo ideal no disco de Poincaré: os lados são arcos, não retas.
  "geometria-nao-euclidiana": (
    <>
      <circle cx="60" cy="60" r="46" className="fill-alternative" />
      <path
        d="M60 14A79.7 79.7 0 0 1 20.2 83A79.7 79.7 0 0 1 99.8 83A79.7 79.7 0 0 1 60 14Z"
        className="fill-primary"
      />
      <circle cx="60" cy="60" r="46" className={eixo} />
    </>
  ),

  // Quatro quartos de círculo em cata-vento: o "x" do logo tem simetria de rotação.
  "grupos-e-simetria": (
    <>
      <path d="M56 56H16A40 40 0 0 1 56 16Z" className="fill-alternative" />
      <path
        d="M56 56H16A40 40 0 0 1 56 16Z"
        transform="rotate(90 60 60)"
        className="fill-primary"
      />
      <path
        d="M56 56H16A40 40 0 0 1 56 16Z"
        transform="rotate(180 60 60)"
        className="fill-computacao"
      />
      <path
        d="M56 56H16A40 40 0 0 1 56 16Z"
        transform="rotate(270 60 60)"
        className="fill-secondary"
      />
    </>
  ),

  // A área sob a curva, aproximada por retângulos.
  integral: (
    <>
      {[20, 34, 48, 62, 76, 90].map((x) => {
        const altura = 22 + 50 * Math.sin((Math.PI * (x - 14)) / 110);
        return (
          <rect
            key={x}
            x={x}
            y={n(100 - altura)}
            width="13"
            height={n(altura)}
            className="fill-alternative"
          />
        );
      })}
      <polyline
        points={curva(
          (x) => 100 - (22 + 50 * Math.sin((Math.PI * (x - 14)) / 110)),
          14,
          108,
        )}
        strokeWidth="4"
        className="stroke-primary"
      />
      <path d="M12 12V100H112" className={eixo} />
    </>
  ),

  // Dominós em cadeia: o primeiro derruba o segundo, que derruba o terceiro...
  "introducao-as-provas-matematicas": (
    <>
      <path d="M8 91.5H112" className={eixo} />
      {DOMINOS.map((d) => (
        <g
          key={d.pivo}
          transform={`rotate(${d.angulo} ${d.pivo} ${DOMINO.chao})`}
        >
          <rect
            x={d.pivo - DOMINO.largura}
            y={DOMINO.chao - DOMINO.altura}
            width={DOMINO.largura}
            height={DOMINO.altura}
            rx="2.5"
            className={d.cor}
          />
          <path
            d={`M${d.pivo - DOMINO.largura + 2} ${DOMINO.chao - DOMINO.altura / 2}H${d.pivo - 2}`}
            strokeWidth="1.5"
            className="stroke-background"
          />
        </g>
      ))}
    </>
  ),

  // A função se aproxima da reta, sem nunca tocá-la.
  "limites-e-funcoes": (
    <>
      <path d="M14 36H112" strokeDasharray="5 5" strokeWidth="4" className="stroke-fisica" />
      <path d="M14 10V104H112" className={eixo} />
      <polyline
        points={curva((x) => 36 + 64 * Math.exp(-(x - 14) / 22), 14, 110)}
        strokeWidth="4"
        className="stroke-primary"
      />
    </>
  ),

  // Um número no plano complexo: módulo e argumento.
  "numeros-complexos": (
    <>
      <circle cx="60" cy="60" r="40" strokeWidth="4" className="stroke-alternative" />
      <path d="M8 60H112M60 8V112" className={eixo} />
      <path d="M85.7 60V29.4H60" strokeDasharray="4 5" className="stroke-primary" />
      <path d="M74 60A14 14 0 0 0 69 49.3" className="stroke-dados" />
      <path d="M60 60L85.7 29.4" strokeWidth="4" className="stroke-secondary" />
      <circle cx="85.7" cy="29.4" r="5.5" className="fill-fisica" />
    </>
  ),

  // O plano de Fano: sete pontos, sete retas (o círculo é uma delas).
  "planos-projetivos-finitos": (
    <>
      <path
        d="M60 14L14 94H106ZM60 14V94M14 94L83 54M106 94L37 54"
        className={eixo}
      />
      <circle cx="60" cy="67.3" r="26.7" className={eixo} />
      <circle cx="60" cy="14" r="6.5" className="fill-fisica" />
      <circle cx="14" cy="94" r="6.5" className="fill-primary" />
      <circle cx="106" cy="94" r="6.5" className="fill-computacao" />
      <circle cx="37" cy="54" r="6.5" className="fill-dados" />
      <circle cx="83" cy="54" r="6.5" className="fill-dados" />
      <circle cx="60" cy="94" r="6.5" className="fill-dados" />
      <circle cx="60" cy="67.3" r="6.5" className="fill-secondary" />
    </>
  ),

  // Árvore de possibilidades de dois lançamentos.
  probabilidade: (
    <>
      <path
        d="M16 60L56 32M16 60L56 88M56 32L102 16M56 32L102 48M56 88L102 72M56 88L102 104"
        className={eixo}
      />
      <circle cx="16" cy="60" r="7" className="fill-secondary" />
      <circle cx="56" cy="32" r="7" className="fill-primary" />
      <circle cx="56" cy="88" r="7" className="fill-dados" />
      <circle cx="102" cy="16" r="7" className="fill-primary" />
      <circle cx="102" cy="48" r="7" className="fill-dados" />
      <circle cx="102" cy="72" r="7" className="fill-primary" />
      <circle cx="102" cy="104" r="7" className="fill-dados" />
    </>
  ),

  "probabilidade-e-martingais": (
    <>
      <path d="M8 60H112" strokeDasharray="5 5" className={eixo} />
      <polyline points={PASSEIO} strokeWidth="4" className="stroke-primary" />
      <circle cx="12" cy="60" r="5" className="fill-secondary" />
      <circle cx="108" cy="40" r="5.5" className="fill-fisica" />
    </>
  ),

  // Fibonacci: quadrados de lados 1, 1, 2, 3, 5, 8 e a espiral áurea.
  "sequencias-e-series": (
    <>
      {FIBONACCI.map((q) => (
        <rect
          key={`${q.x}-${q.y}`}
          x={q.x}
          y={q.y}
          width={q.lado}
          height={q.lado}
          className={q.cor}
        />
      ))}
      <path d={ESPIRAL} strokeWidth="2.5" className="stroke-background" />
    </>
  ),

  "teoria-dos-numeros": (
    <>
      {CRIVO.map((p) => (
        <circle
          key={`${p.x}-${p.y}`}
          cx={p.x}
          cy={p.y}
          r="6.5"
          className={p.primo ? "fill-secondary" : "fill-alternative"}
        />
      ))}
    </>
  ),

  // Seno e cosseno num período, defasados de um quarto; onde se cruzam, sen = cos.
  trigonometria: (
    <>
      <path d="M8 60H114M14 14V106" className={eixo} />
      <polyline
        points={curva((x) => 60 - 34 * Math.cos((2 * Math.PI * (x - 14)) / 96), 14, 110)}
        strokeWidth="4"
        className="stroke-dados"
      />
      <polyline
        points={curva((x) => 60 - 34 * Math.sin((2 * Math.PI * (x - 14)) / 96), 14, 110)}
        strokeWidth="4"
        className="stroke-primary"
      />
      <circle cx="26" cy="36" r="5" className="fill-fisica" />
      <circle cx="74" cy="84" r="5" className="fill-fisica" />
    </>
  ),
};

interface CourseFigureProps {
  slug: string;
  className?: string;
}

export default function CourseFigure({ slug, className }: CourseFigureProps) {
  const figura = FIGURAS[slug];
  if (!figura) return null;

  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 120 120"
      fill="none"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      {figura}
    </svg>
  );
}
