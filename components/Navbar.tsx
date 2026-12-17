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
          aria-label={
            sessionUser
              ? `Navegação do perfil ${ROLE_LABELS[sessionUser.role]}`
              : "Navegação principal"
          }
          className="hidden items-center gap-6 lg:flex"
        >
          {activeLinks.map((item) => {
            const isActive = sessionUser !== null && pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                className={`whitespace-nowrap text-sm transition-colors hover:text-primary ${
                  isActive
                    ? "font-semibold text-primary"
                    : "font-medium text-secondary/90"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex shrink-0 items-center gap-3">
          {sessionUser ? (
            <div
              ref={accountMenuRef}
              className="relative hidden items-center sm:inline-flex"
            >
              <Link
                href="/painel"
                className="rounded-l-lg bg-secondary px-3.5 py-2 text-sm font-semibold text-white transition-colors hover:bg-primary"
              >
                {ROLE_LABELS[sessionUser.role]}
              </Link>
              <button
                type="button"
                onClick={() => setAccountMenuOpen((prev) => !prev)}
                aria-expanded={accountMenuOpen}
                aria-haspopup="menu"
                aria-label="Opções da conta"
                className="inline-flex items-center justify-center rounded-r-lg border-l border-white/20 bg-secondary px-2 py-2 text-white transition-colors hover:bg-primary"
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
                  className="absolute right-0 top-full z-50 mt-2 w-60 rounded-xl border border-secondary/15 bg-surface p-3 shadow-lg"
                >
                  <div className="border-b border-secondary/10 pb-2.5">
                    <p className="truncate font-display text-sm font-bold text-secondary">
                      {sessionUser.full_name}
                    </p>
                    <p className="truncate font-mono text-[11px] text-text/70">
                      {sessionUser.email}
                    </p>
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={handleLogout}
                    className="mt-2 w-full rounded-lg px-3 py-2 text-left text-xs font-semibold text-fisica transition-colors hover:bg-fisica/10"
                  >
                    Sair da conta
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Link
              href="/entrar"
              className="hidden rounded-lg bg-secondary px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-primary sm:inline-flex"
            >
              Entrar
            </Link>
          )}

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
            {activeLinks.map((item) => {
              const isActive = sessionUser !== null && pathname === item.href;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={() => setMenuOpen(false)}
                    aria-current={isActive ? "page" : undefined}
                    className={`block rounded-lg px-3 py-2.5 text-base transition-colors hover:bg-alternative/60 ${
                      isActive
                        ? "font-semibold text-primary"
                        : "font-medium text-secondary"
                    }`}
                  >
                    {item.label}
                  </Link>
                </li>
              );
            })}
            <li className="mt-2 border-t border-secondary/10 pt-2 sm:hidden">
              {sessionUser ? (
                <div className="space-y-1.5">
                  <Link
                    href="/painel"
                    onClick={() => setMenuOpen(false)}
                    className="block rounded-lg bg-secondary px-4 py-2.5 text-center text-sm font-semibold text-white transition-colors hover:bg-primary"
                  >
                    {ROLE_LABELS[sessionUser.role]}
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="block w-full rounded-lg px-4 py-2 text-center text-xs font-semibold text-fisica transition-colors hover:bg-fisica/10"
                  >
                    Sair da conta
                  </button>
                </div>
              ) : (
                <Link
                  href="/entrar"
                  onClick={() => setMenuOpen(false)}
                  className="block rounded-lg bg-secondary px-4 py-2.5 text-center text-sm font-semibold text-white transition-colors hover:bg-primary"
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
