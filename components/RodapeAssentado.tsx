"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { aguardarRedeAssentar } from "@/lib/api";

interface RodapeAssentadoProps {
  className: string;
  children: ReactNode;
}

/**
 * Casca do <footer>. No painel (`/painel/...`) as telas começam curtas, com
 * "Carregando...", e crescem quando os dados chegam; com o rodapé visível ele
 * aparecia colado no aviso e era empurrado para baixo (salto de layout). Aqui
 * ele continua ocupando o seu lugar, mas fica invisível até a tela assentar
 * (sem chamadas à API em andamento por um instante). Fora do painel não faz
 * nada, e depois de assentar o rodapé fica exatamente como sempre foi.
 */
export default function RodapeAssentado({
  className,
  children,
}: RodapeAssentadoProps) {
  const pathname = usePathname();
  const [assentadoEm, setAssentadoEm] = useState<string | null>(null);
  const assentado = !pathname.startsWith("/painel") || assentadoEm === pathname;

  useEffect(() => {
    if (assentado) return;
    let ativo = true;
    aguardarRedeAssentar().then(() => {
      if (ativo) setAssentadoEm(pathname);
    });
    return () => {
      ativo = false;
    };
  }, [assentado, pathname]);

  return (
    <footer className={assentado ? className : `${className} invisible`}>
      {children}
    </footer>
  );
}
