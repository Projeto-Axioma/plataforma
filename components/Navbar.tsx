"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type ToggleEvent,
} from "react";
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

const semAssinatura = () => () => {};

/** O navegador tem a API de popover (Baseline 2025)? Sem ela, vale o caminho antigo. */
function navegadorTemPopover(): boolean {
  return (
    typeof HTMLElement !== "undefined" &&
    Object.prototype.hasOwnProperty.call(HTMLElement.prototype, "popover")
  );
}

function fecharPopover(elemento: HTMLElement | null) {
  if (elemento?.matches(":popover-open")) elemento.hidePopover();
}

/*
 * Os dois menus (o do celular e o da conta) são `popover="auto"` abertos pelo
 * próprio botão (`popovertarget`). O navegador fecha ao tocar fora, com Esc e
 * com o Voltar do Android, e devolve o foco ao botão. Na camada superior o
 * popover não ocupa lugar na página, então:
 *  - o menu do celular fica preso logo abaixo da barra, e um espaçador no
 *    cabeçalho, com a altura dele, empurra o conteúdo como antes;
 *  - o menu da conta é posicionado a partir do grupo de botões da conta.
 * No servidor e em navegador sem popover vale o caminho antigo, com estado.
 */
export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const usaPopover = useSyncExternalStore(
    semAssinatura,
    navegadorTemPopover,
    () => false,
  );

  // Rota em que cada menu foi aberto: ao mudar de rota, o menu conta como fechado.
  const [menuAbertoEm, setMenuAbertoEm] = useState<string | null>(null);
  const [contaAbertaEm, setContaAbertaEm] = useState<string | null>(null);
  const [sessionUser, setSessionUser] = useState<AuthUser | null>(null);
  const menuOpen = menuAbertoEm === pathname;
  const accountMenuOpen = contaAbertaEm === pathname;

  const accountMenuRef = useRef<HTMLDivElement>(null);
  const barraRef = useRef<HTMLDivElement>(null);
  const menuPopoverRef = useRef<HTMLDivElement>(null);
  const contaPopoverRef = useRef<HTMLDivElement>(null);
  const espacadorRef = useRef<HTMLDivElement>(null);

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

  // Caminho sem popover: Esc fecha os dois, clique fora fecha o da conta.
  useEffect(() => {
    if (usaPopover || (!menuOpen && !accountMenuOpen)) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMenuAbertoEm(null);
        setContaAbertaEm(null);
      }
    }

    function handleClickOutside(event: MouseEvent) {
      if (
        accountMenuRef.current &&
        !accountMenuRef.current.contains(event.target as Node)
      ) {
        setContaAbertaEm(null);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("mousedown", handleClickOutside);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("mousedown", handleClickOutside);
    };
  }, [usaPopover, menuOpen, accountMenuOpen]);

  // Ao mudar de rota (inclusive voltar/avançar), os popovers abertos fecham.
  useLayoutEffect(() => {
    fecharPopover(menuPopoverRef.current);
    fecharPopover(contaPopoverRef.current);
  }, [pathname]);

  /** Coloca os popovers onde os menus ficavam: abaixo da barra e abaixo da conta. */
  const posicionarMenus = useCallback(() => {
    const barra = barraRef.current;
    const menu = menuPopoverRef.current;
    if (barra && menu) {
      menu.style.top = `${barra.getBoundingClientRect().bottom}px`;
    }
    const conta = accountMenuRef.current;
    const contaMenu = contaPopoverRef.current;
    if (conta && contaMenu) {
      const caixa = conta.getBoundingClientRect();
      contaMenu.style.top = `${caixa.bottom}px`;
      contaMenu.style.right = `${document.documentElement.clientWidth - caixa.right}px`;
    }
  }, []);

  // Enquanto um menu está aberto, acompanha rolagem e mudança de tamanho.
  useEffect(() => {
    if (!usaPopover || (!menuOpen && !accountMenuOpen)) return;
    let quadro = 0;
    const agendar = () => {
      cancelAnimationFrame(quadro);
      quadro = requestAnimationFrame(posicionarMenus);
    };
    const observador = new ResizeObserver(posicionarMenus);
    if (barraRef.current) observador.observe(barraRef.current);
    if (accountMenuRef.current) observador.observe(accountMenuRef.current);
    window.addEventListener("resize", agendar);
    window.addEventListener("scroll", agendar, { passive: true });
    return () => {
      cancelAnimationFrame(quadro);
      observador.disconnect();
      window.removeEventListener("resize", agendar);
      window.removeEventListener("scroll", agendar);
    };
  }, [usaPopover, menuOpen, accountMenuOpen, posicionarMenus]);

  // O espaçador tem sempre a altura do menu do celular (zero quando fechado),
  // ajustada antes da pintura para o conteúdo descer no mesmo quadro.
  useEffect(() => {
    if (!usaPopover) return;
    const menu = menuPopoverRef.current;
    const espacador = espacadorRef.current;
    if (!menu || !espacador) return;
    const observador = new ResizeObserver(() => {
      espacador.style.height = `${menu.offsetHeight}px`;
    });
    observador.observe(menu);
    return () => observador.disconnect();
  }, [usaPopover]);

  function aoAlternarMenu(event: ToggleEvent<HTMLDivElement>) {
    if (event.newState === "open") posicionarMenus();
    setMenuAbertoEm(event.newState === "open" ? pathname : null);
  }

  function aoAlternarConta(event: ToggleEvent<HTMLDivElement>) {
    if (event.newState === "open") posicionarMenus();
    setContaAbertaEm(event.newState === "open" ? pathname : null);
  }

  function fecharMenu() {
    if (usaPopover) fecharPopover(menuPopoverRef.current);
    setMenuAbertoEm(null);
  }

  async function handleLogout() {
    fecharPopover(contaPopoverRef.current);
    fecharPopover(menuPopoverRef.current);
    setContaAbertaEm(null);
    setMenuAbertoEm(null);
    await logoutSession().catch(() => undefined);
    setSessionUser(null);
    router.push("/entrar");
    router.refresh();
  }

  const activeLinks = sessionUser
    ? ROLE_NAV_LINKS[sessionUser.role]
    : PUBLIC_NAV_LINKS;

  const conteudoDaConta = sessionUser ? (
    <>
      <div className="border-b border-secondary/20 pb-3">
        <p className="truncate font-display text-base font-semibold text-text">
          {sessionUser.full_name}
        </p>
        <p className="truncate text-sm text-text/80">{sessionUser.email}</p>
      </div>
      <button
        type="button"
        role="menuitem"
        onClick={handleLogout}
        className="mt-2 w-full px-1 py-2 text-left font-display text-base font-medium text-fisica underline-offset-4 hover:underline"
      >
        Sair da conta
      </button>
    </>
  ) : null;

  const menuDoCelular = (
    <nav
      id={menuOpen ? "menu-mobile" : undefined}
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
                onClick={fecharMenu}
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
                onClick={fecharMenu}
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
              onClick={fecharMenu}
              className="botao botao-principal w-full"
            >
              Entrar
            </Link>
          )}
        </li>
      </ul>
    </nav>
  );

  return (
    <header className="sticky top-0 z-50 w-full bg-surface/95 backdrop-blur-sm">
      <div
        ref={barraRef}
        className="mx-auto flex max-w-[calc(var(--container-pagina)+6rem)] items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-12"
      >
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
                onClick={
                  usaPopover
                    ? undefined
                    : () =>
                        setContaAbertaEm((atual) =>
                          atual === pathname ? null : pathname,
                        )
                }
                popoverTarget={usaPopover ? "menu-conta" : undefined}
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

              {usaPopover ? (
                // Na camada superior: `fixed`, com topo e direita medidos do grupo da conta.
                <div
                  ref={contaPopoverRef}
                  id="menu-conta"
                  popover="auto"
                  onBeforeToggle={aoAlternarConta}
                  role="menu"
                  aria-label="Menu da conta"
                  className="painel fixed bottom-auto left-auto mt-2 h-auto w-64 overflow-visible p-4 text-text max-sm:hidden"
                >
                  {conteudoDaConta}
                </div>
              ) : (
                accountMenuOpen && (
                  <div
                    role="menu"
                    aria-label="Menu da conta"
                    className="painel absolute right-0 top-full z-50 mt-2 w-64 p-4"
                  >
                    {conteudoDaConta}
                  </div>
                )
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
            onClick={
              usaPopover
                ? undefined
                : () =>
                    setMenuAbertoEm((atual) =>
                      atual === pathname ? null : pathname,
                    )
            }
            popoverTarget={usaPopover ? "menu-mobile-popover" : undefined}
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

          {usaPopover && (
            // Na camada superior, de ponta a ponta, logo abaixo da barra.
            <div
              ref={menuPopoverRef}
              id="menu-mobile-popover"
              popover="auto"
              onBeforeToggle={aoAlternarMenu}
              className="fixed bottom-auto left-0 right-0 h-auto w-auto overflow-visible bg-transparent text-text lg:hidden"
            >
              {menuDoCelular}
            </div>
          )}
        </div>
      </div>

      {usaPopover ? (
        // Ocupa no cabeçalho a altura do menu aberto, como o menu fazia antes.
        <div ref={espacadorRef} aria-hidden="true" className="lg:hidden" />
      ) : (
        menuOpen && menuDoCelular
      )}
    </header>
  );
}
