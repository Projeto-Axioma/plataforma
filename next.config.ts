import type { NextConfig } from "next";

const apiOrigin = (
  process.env.API_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:5001"
).replace(/\/+$/, "");

const isDev = process.env.NODE_ENV !== "production";

// Política completa, por enquanto só em modo de relatório (não bloqueia nada): as
// violações aparecem no console do navegador. Depois de conferir os painéis
// autenticados sem violação, promover para `Content-Security-Policy`
// (docs/seguranca/tarefas-pendentes.md, tarefa T-14). O site não carrega nada de outra origem.
const reportOnlyContentSecurityPolicy = [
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
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
  {
    key: "Content-Security-Policy-Report-Only",
    value: reportOnlyContentSecurityPolicy,
  },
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
    return [{ source: "/:path*", headers: securityHeaders }];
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
