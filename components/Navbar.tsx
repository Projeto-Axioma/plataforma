"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  PUBLIC_NAV_LINKS,
  ROLE_LABELS,
  ROLE_NAV_LINKS,
} from "@/config/navigation";
import { EDITION_CONFIG } from "@/config/edition";
import {
  AUTH_CHANGED_EVENT,
  getSessionStatus,
  logoutSession,
  type AuthUser,
} from "@/lib/api";

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();

  const [menuOpen, setMenuOpen] = useState(false);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [sessionUser, setSessionUser] = useState<AuthUser | null>(null);

  const accountMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;

    function loadSession() {
      getSessionStatus()
        .then((status) => {
          if (active) {
            setSessionUser(status.authenticated ? status.user : null);
          }
        })
        .catch(() => undefined);
    }

    loadSession();
    window.addEventListener(AUTH_CHANGED_EVENT, loadSession);

    return () => {
      active = false;
      window.removeEventListener(AUTH_CHANGED_EVENT, loadSession);
    };
  }, [pathname]);

  useEffect(() => {
    if (!menuOpen && !accountMenuOpen) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMenuOpen(false);
        setAccountMenuOpen(false);
      }
    }

    function handleClickOutside(event: MouseEvent) {
      if (
        accountMenuRef.current &&
        !accountMenuRef.current.contains(event.target as Node)
      ) {
        setAccountMenuOpen(false);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("mousedown", handleClickOutside);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("mousedown", handleClickOutside);
    };
  }, [menuOpen, accountMenuOpen]);

  async function handleLogout() {
    setAccountMenuOpen(false);
    setMenuOpen(false);
    await logoutSession().catch(() => undefined);
    setSessionUser(null);
    router.push("/entrar");
    router.refresh();
  }

  const activeLinks = sessionUser
    ? ROLE_NAV_LINKS[sessionUser.role]
    : PUBLIC_NAV_LINKS;

  return (
    <header className="sticky top-0 z-50 w-full bg-surface/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-[calc(var(--container-pagina)+6rem)] items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-12">
        <Link
          href="/"
          className="flex shrink-0 items-center py-0.5 transition-opacity hover:opacity-80"
          aria-label="Projeto Axioma, voltar ao início"
        >
          <Image
            src="/brand/axioma-wordmark.svg"
            alt="Axioma"
            width={161}
            height={32}
            priority
            className="h-7 w-auto sm:h-8"
          />
        </Link>

        <nav
          aria-label={
            sessionUser
              ? `Navegação do perfil ${ROLE_LABELS[sessionUser.role]}`
              : "Navegação principal"
          }
          className="hidden items-center gap-7 lg:flex"
        >
          {activeLinks.map((item) => {
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                className="link-menu whitespace-nowrap text-[1.0625rem]"
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex shrink-0 items-center gap-4">
          <a
            href={EDITION_CONFIG.impaTechUrl}
            target="_blank"
            rel="noopener noreferrer"
            aria-label="IMPA Tech, abrir o site em nova aba"
            className="inline-flex items-center py-1 transition-opacity hover:opacity-70"
          >
            {/* Logo oficial, baixado de impatech.edu.br (tema do site institucional). */}
            <Image
              src="/brand/impatech-logo-oficial.png"
              alt=""
              width={370}
              height={50}
              className="h-4 w-auto sm:h-5"
            />
          </a>

          {sessionUser ? (
            <div
              ref={accountMenuRef}
              className="relative hidden items-stretch sm:inline-flex"
            >
              <Link
                href="/painel"
                className="botao botao-principal botao-pequeno"
              >
                {ROLE_LABELS[sessionUser.role]}
              </Link>
              <button
                type="button"
                onClick={() => setAccountMenuOpen((prev) => !prev)}
                aria-expanded={accountMenuOpen}
                aria-haspopup="menu"
                aria-label="Opções da conta"
                className="inline-flex min-h-11 items-center justify-center border-l border-white/30 bg-secondary px-2.5 text-white transition-colors hover:bg-text"
              >
                <svg
                  aria-hidden="true"
                  viewBox="0 0 20 20"
                  fill="currentColor"
                  className="h-4 w-4"
                >
                  <path
                    fillRule="evenodd"
                    d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z"
                    clipRule="evenodd"
                  />
                </svg>
              </button>

              {accountMenuOpen && (
                <div
                  role="menu"
                  aria-label="Menu da conta"
                  className="painel absolute right-0 top-full z-50 mt-2 w-64 p-4"
                >
                  <div className="border-b border-secondary/20 pb-3">
                    <p className="truncate font-display text-base font-semibold text-text">
                      {sessionUser.full_name}
                    </p>
                    <p className="truncate text-sm text-text/80">
                      {sessionUser.email}
                    </p>
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={handleLogout}
                    className="mt-2 w-full px-1 py-2 text-left font-display text-base font-medium text-fisica underline-offset-4 hover:underline"
                  >
                    Sair da conta
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Link
              href="/entrar"
              className="botao botao-principal botao-pequeno hidden sm:inline-flex"
            >
              Entrar
            </Link>
          )}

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
            className="inline-flex h-11 w-11 items-center justify-center border-2 border-secondary text-secondary transition-colors hover:bg-secondary hover:text-white lg:hidden"
            style={{ borderTopRightRadius: "0.95rem" }}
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
                <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
              </svg>
            )}
          </button>
        </div>
      </div>

      {menuOpen && (
        <nav
          id="menu-mobile"
          aria-label="Navegação mobile"
          className="surgir border-t border-secondary/20 bg-surface px-4 py-4 sm:px-6 lg:px-12 lg:hidden"
        >
          <ul className="flex flex-col">
            {activeLinks.map((item) => {
              const isActive = pathname === item.href;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={() => setMenuOpen(false)}
                    aria-current={isActive ? "page" : undefined}
                    className={`block px-1 py-3 font-display text-lg font-medium underline-offset-8 hover:text-secondary ${
                      isActive
                        ? "text-secondary underline decoration-2"
                        : "text-text"
                    }`}
                  >
                    {item.label}
                  </Link>
                </li>
              );
            })}
            <li className="mt-3 border-t border-secondary/20 pt-4 sm:hidden">
              {sessionUser ? (
                <div className="space-y-2">
                  <Link
                    href="/painel"
                    onClick={() => setMenuOpen(false)}
                    className="botao botao-principal w-full"
                  >
                    {ROLE_LABELS[sessionUser.role]}
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="block w-full px-1 py-2 text-center font-display text-base font-medium text-fisica underline-offset-4 hover:underline"
                  >
                    Sair da conta
                  </button>
                </div>
              ) : (
                <Link
                  href="/entrar"
                  onClick={() => setMenuOpen(false)}
                  className="botao botao-principal w-full"
                >
                  Entrar
                </Link>
              )}
            </li>
          </ul>
        </nav>
      )}
    </header>
  );
}
