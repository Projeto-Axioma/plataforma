import type { Metadata } from "next";
import {
  Atkinson_Hyperlegible_Mono,
  Atkinson_Hyperlegible_Next,
  Jost,
} from "next/font/google";
import Navbar from "@/components/Navbar";
import { hasPublishedPosts } from "@/lib/blog-public";
import "./globals.css";

// Direção "Compasso": Jost em títulos, menu e botões (geométrica, o "o" é um
// círculo, como o ponto do logo); Atkinson Hyperlegible Next no texto corrido;
// a Mono só entra em tabelas de horários, vagas e notas.
const jost = Jost({
  variable: "--font-jost",
  subsets: ["latin"],
});

// O Next ainda não tem métricas de fonte reserva para as duas Atkinson novas,
// então o ajuste automático fica desligado nelas.
const atkinson = Atkinson_Hyperlegible_Next({
  variable: "--font-atkinson",
  subsets: ["latin"],
  adjustFontFallback: false,
});

const atkinsonMono = Atkinson_Hyperlegible_Mono({
  variable: "--font-atkinson-mono",
  subsets: ["latin"],
  adjustFontFallback: false,
  // Só aparece em tabelas; sem preload ela não disputa banda com as fontes do texto.
  preload: false,
});

export const metadata: Metadata = {
  title: "Projeto Axioma — IMPA Tech",
  description:
    "Projeto de extensão do IMPA Tech com aulas gratuitas de matemática universitária aos sábados para estudantes do 8º ano do fundamental ao 3º ano do médio no Rio de Janeiro.",
  openGraph: {
    title: "Projeto Axioma — IMPA Tech",
    description:
      "Projeto de extensão do IMPA Tech com aulas gratuitas de matemática universitária aos sábados para estudantes do 8º ano do fundamental ao 3º ano do médio no Rio de Janeiro.",
    locale: "pt_BR",
    type: "website",
    siteName: "Projeto Axioma — IMPA Tech",
  },
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="pt-BR"
      className={`${jost.variable} ${atkinson.variable} ${atkinsonMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-surface font-sans text-text selection:bg-alternative selection:text-text">
        <a
          href="#conteudo-principal"
          className="botao botao-principal botao-pequeno sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:max-w-[calc(100%-2rem)] focus:px-5 focus:py-2"
        >
          Pular para o conteúdo principal
        </a>
        <Navbar showBlog={await hasPublishedPosts()} />
        {children}
      </body>
    </html>
  );
}
