"use client";

import Link from "next/link";
import { useState, type ComponentProps } from "react";

/**
 * Menus e destaques reúnem links para várias páginas. Só antecipa
 * o destino que a pessoa apontou, tocou ou alcançou pelo teclado. Os botões
 * principais de cada página continuam com a antecipação padrão do Next.
 */
export default function NavigationLink(
  props: Pick<
    ComponentProps<typeof Link>,
    | "href"
    | "children"
    | "className"
    | "aria-label"
    | "aria-current"
    | "onClick"
  >,
) {
  const [intent, setIntent] = useState(false);
  const prepare = () => setIntent(true);

  return (
    <Link
      {...props}
      prefetch={intent ? null : false}
      onMouseEnter={prepare}
      onFocus={prepare}
      onTouchStart={prepare}
    />
  );
}
