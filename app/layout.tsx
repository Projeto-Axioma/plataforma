import type { Metadata } from "next";
import { Montserrat, Plus_Jakarta_Sans, DM_Mono } from "next/font/google";
import Navbar from "@/components/Navbar";
import "./globals.css";

const montserrat = Montserrat({
  variable: "--font-montserrat",
  subsets: ["latin"],
  weight: ["500", "600", "700"],
});

const plusJakartaSans = Plus_Jakarta_Sans({
  variable: "--font-plus-jakarta",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const dmMono = DM_Mono({
  variable: "--font-dm-mono",
  subsets: ["latin"],
  weight: ["400", "500"],
});

export const metadata: Metadata = {
  title: "Projeto Axioma — IMPA Tech",
  description:
    "Projeto de extensão do IMPA Tech com aulas gratuitas e presenciais de matemática universitária para estudantes do ensino médio no Rio de Janeiro.",
  openGraph: {
    title: "Projeto Axioma — IMPA Tech",
    description:
      "Projeto de extensão do IMPA Tech com aulas gratuitas e presenciais de matemática universitária para estudantes do ensino médio no Rio de Janeiro.",
    locale: "pt_BR",
    type: "website",
    siteName: "Projeto Axioma — IMPA Tech",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="pt-BR"
      className={`${montserrat.variable} ${plusJakartaSans.variable} ${dmMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-background font-sans text-text selection:bg-alternative selection:text-secondary">
        <a
          href="#conteudo-principal"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-secondary focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
        >
          Pular para o conteúdo principal
        </a>
        <Navbar />
        {children}
      </body>
    </html>
  );
}
