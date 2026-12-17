"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";

const NAV_LINKS = [
  { label: "Sobre", href: "/#sobre" },
  { label: "Catálogo", href: "/#catalogo" },
  { label: "Equipe", href: "/equipe" },
  { label: "Seleção", href: "/#selecao" },
  { label: "Contato", href: "/#contato" },
];

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (!menuOpen) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMenuOpen(false);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [menuOpen]);

  return (
    <header className="sticky top-0 z-50 w-full border-b border-secondary/15 bg-background/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link
          href="/"
          className="flex shrink-0 items-center gap-2.5 rounded-lg py-0.5 transition-opacity hover:opacity-85"
          aria-label="Projeto Axioma — Voltar ao início"
        >
          <Image
            src="/brand/axioma-simbolo.png"
            alt=""
            width={58}
            height={28}
            priority
            className="h-6 w-auto sm:h-7"
          />
          <Image
            src="/brand/axioma-wordmark.svg"
            alt="Axioma"
            width={126}
            height={25}
            priority
            className="h-5 w-auto sm:h-6"
          />
        </Link>

        <nav
          aria-label="Navegação principal"
          className="hidden items-center gap-6 lg:flex"
        >
          {NAV_LINKS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="whitespace-nowrap text-sm font-medium text-secondary/90 transition-colors hover:text-primary"
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="flex shrink-0 items-center gap-3">
          <Link
            href="/entrar"
            className="hidden rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-primary sm:inline-flex"
          >
            Entrar
          </Link>
          <div className="hidden h-5 w-px bg-secondary/15 sm:block" />
          <Image
            src="/brand/impatech-logo.svg"
            alt="Logo IMPA Tech"
            width={56}
            height={32}
            className="h-7 w-auto sm:h-8"
          />

          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-expanded={menuOpen}
            aria-controls="menu-mobile"
            aria-label={
              menuOpen
                ? "Fechar menu de navegação"
                : "Abrir menu de navegação"
            }
            className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-secondary/20 bg-surface text-secondary transition-colors hover:bg-alternative/60 lg:hidden"
          >
            {menuOpen ? (
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                className="h-5 w-5"
              >
                <path d="M6 6l12 12M18 6L6 18" strokeLinecap="round" />
              </svg>
            ) : (
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                className="h-5 w-5"
              >
                <path
                  d="M4 7h16M4 12h16M4 17h16"
                  strokeLinecap="round"
                />
              </svg>
            )}
          </button>
        </div>
      </div>

      {menuOpen && (
        <nav
          id="menu-mobile"
          aria-label="Navegação mobile"
          className="border-t border-secondary/15 bg-surface px-4 py-4 sm:px-6 lg:hidden"
        >
          <ul className="flex flex-col gap-1">
            {NAV_LINKS.map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  onClick={() => setMenuOpen(false)}
                  className="block rounded-lg px-3 py-2.5 text-base font-medium text-secondary transition-colors hover:bg-alternative/60"
                >
                  {item.label}
                </Link>
              </li>
            ))}
            <li className="mt-2 border-t border-secondary/10 pt-2 sm:hidden">
              <Link
                href="/entrar"
                onClick={() => setMenuOpen(false)}
                className="block rounded-lg bg-secondary px-4 py-2.5 text-center text-sm font-semibold text-white transition-colors hover:bg-primary"
              >
                Entrar
              </Link>
            </li>
          </ul>
        </nav>
      )}
    </header>
  );
}
