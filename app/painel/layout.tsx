import type { Metadata } from "next";

// Todas as telas do painel exigem login e não devem aparecer em buscadores (WEB-09).
// O app/robots.ts também desautoriza /painel; aqui o `noindex` vale para cada página.
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default function PainelLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return children;
}
