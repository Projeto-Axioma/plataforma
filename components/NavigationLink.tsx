"use client";

import Link, { useLinkStatus } from "next/link";
import { useState, type ComponentProps } from "react";

type NavigationLinkProps = Pick<
  ComponentProps<typeof Link>,
  "href" | "children" | "className" | "aria-label" | "aria-current" | "onClick"
> & {
  /**
   * Antecipa a página assim que o link aparece na tela. Vale para o menu do
   * celular: os links só aparecem quando a pessoa abre o menu, e aí a página
   * escolhida já está pronta no toque.
   */
  antecipaAoAparecer?: boolean;
  /** Mostra um indicador ao lado do texto enquanto a página carrega. */
  mostraCarregando?: boolean;
};

/** Três pontinhos que pulsam enquanto a navegação não termina. */
function IndicadorCarregando() {
  const { pending } = useLinkStatus();
  return (
    <span aria-hidden="true" className="link-carregando" data-pendente={pending ? "" : undefined}>
      <span />
      <span />
      <span />
    </span>
  );
}

/**
 * Menus e destaques reúnem links para várias páginas. Por padrão só antecipa
 * o destino que a pessoa apontou, tocou ou alcançou pelo teclado. Os botões
 * principais de cada página continuam com a antecipação padrão do Next.
 */
export default function NavigationLink({
  antecipaAoAparecer = false,
  mostraCarregando = false,
  children,
  ...props
}: NavigationLinkProps) {
  const [intent, setIntent] = useState(false);
  const prepare = () => setIntent(true);

  return (
    <Link
      {...props}
      prefetch={antecipaAoAparecer || intent ? null : false}
      onMouseEnter={prepare}
      onFocus={prepare}
      onTouchStart={prepare}
    >
      {mostraCarregando ? (
        <span className="flex items-center justify-between gap-3">
          <span>{children}</span>
          <IndicadorCarregando />
        </span>
      ) : (
        children
      )}
    </Link>
  );
}
