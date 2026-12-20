import type { MetadataRoute } from "next";

// Mesma regra de lib/site.ts (branch seo/llms-txt): o robots.ts fica autocontido aqui para
// não depender de um arquivo que só existe naquela branch.
const SITE_URL = (
  process.env.NEXT_PUBLIC_SITE_URL || "https://axioma-impatech.vercel.app"
).replace(/\/$/, "");

// Áreas logadas e de autenticação ficam fora dos buscadores.
const PRIVADO = ["/painel", "/api/", "/entrar", "/cadastro", "/recuperar-senha"];

// Robôs de busca e de assistentes de IA liberados explicitamente.
const ROBOS_IA = [
  "GPTBot",
  "OAI-SearchBot",
  "ChatGPT-User",
  "PerplexityBot",
  "Perplexity-User",
  "ClaudeBot",
  "Claude-SearchBot",
  "Claude-User",
  "Google-Extended",
  "Applebot-Extended",
];

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      { userAgent: "*", allow: "/", disallow: PRIVADO },
      { userAgent: ROBOS_IA, allow: "/", disallow: PRIVADO },
    ],
    sitemap: `${SITE_URL}/sitemap.xml`,
    host: SITE_URL,
  };
}
