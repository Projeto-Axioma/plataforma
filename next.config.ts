import type { NextConfig } from "next";

const apiOrigin = (
  process.env.API_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:5001"
).replace(/\/+$/, "");

const isDev = process.env.NODE_ENV !== "production";

// Política de conteúdo completa, em modo que bloqueia (WEB-02). Foi conferida em Chrome com
// os cinco perfis do login de desenvolvimento, em 99 páginas (públicas e todos os painéis),
// mais o download de CSV por blob:, o QR em data: e as fotos da equipe: nenhuma violação
// enquanto estava em modo de relatório e depois de promovida. O Safari ainda não foi
// conferido. O site não carrega nada de outra origem.
// Com 'unsafe-inline' em script-src a política não barra script embutido; para isso seria
// preciso CSP com nonce, que desliga a geração estática das páginas.
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  `connect-src 'self'${isDev ? " ws: wss:" : ""}`,
  "object-src 'none'",
  "frame-src 'none'",
  "worker-src 'self' blob:",
  "manifest-src 'self'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

// Cabeçalhos que não mudam o comportamento do site para quem o usa normalmente.
const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // O painel não pode ser emoldurado por outro site (clickjacking nos botões de ação).
  { key: "X-Frame-Options", value: "DENY" },
  // frame-ancestors 'none' já faz parte da política completa.
  { key: "Content-Security-Policy", value: contentSecurityPolicy },
  {
    key: "Permissions-Policy",
    value:
      "camera=(), microphone=(), geolocation=(), payment=(), usb=(), browsing-topics=()",
  },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  ...(isDev
    ? []
    : [
        {
          key: "Strict-Transport-Security",
          value: "max-age=63072000; includeSubDomains",
        },
      ]),
];

const nextConfig: NextConfig = {
  output: process.env.DOCKER_BUILD === "true" ? "standalone" : undefined,
  poweredByHeader: false,
  // O otimizador de imagens (/_next/image) só aceita as imagens estáticas do site (WEB-04).
  // As fotos da equipe vêm da API pelo proxy e usam `unoptimized` (não passam pelo
  // otimizador); por isso /api/backend/... fica de fora de propósito.
  images: {
    localPatterns: [
      { pathname: "/images/**", search: "" },
      { pathname: "/brand/**", search: "" },
    ],
  },
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // Logos e símbolos mudam raramente: um dia de cache no navegador e uma semana de
      // revalidação em segundo plano. Os cabeçalhos de segurança acima valem aqui também.
      {
        source: "/brand/:path*",
        headers: [
          {
            key: "Cache-Control",
            value: "public, max-age=86400, stale-while-revalidate=604800",
          },
        ],
      },
    ];
  },
  // Quem procurar o blog pelo endereço de sempre chega ao Postulado.
  async redirects() {
    return [
      {
        source: "/blog/:path*",
        destination: "/postulado/:path*",
        permanent: false,
      },
    ];
  },
  // Só as rotas da API versionada passam pelo proxy. O resto da API (/docs, /redoc,
  // /openapi.json, /health) não é publicado na origem do site (WEB-01). Todo uso do
  // proxy no código começa por /api/backend/api/v1/ (lib/api.ts, lib/team.ts e o
  // redirecionamento do OAuth em api/app/api/v1/auth.py).
  async rewrites() {
    return [
      {
        source: "/api/backend/api/v1/:path*",
        destination: `${apiOrigin}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
