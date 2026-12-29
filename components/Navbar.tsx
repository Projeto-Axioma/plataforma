"use client";

import Image from "next/image";
import NavigationLink from "@/components/NavigationLink";
import PostuladoMark from "@/components/blog/PostuladoMark";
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
  BLOG_NAV_LINK,
  publicNavLinks,
  ROLE_LABELS,
  ROLE_NAV_LINKS,
  type NavItem,
} from "@/config/navigation";
import { EDITION_CONFIG } from "@/config/edition";
import {
  AUTH_CHANGED_EVENT,
  getSessionStatus,
  logoutAllSessions,
  logoutSession,
  type AuthUser,
} from "@/lib/api";

const semAssinatura = () => () => {};

/** O blog aparece no menu com o desenho do nome; as outras páginas, em texto. */
function rotuloDoMenu(item: NavItem) {
  return item === BLOG_NAV_LINK ? <PostuladoMark withLegend /> : item.label;
}

/** O navegador tem a API de popover (Baseline 2025)? Sem ela, vale o caminho antigo. */
function navegadorTemPopover(): boolean {
  return (
    typeof HTMLElement !== "undefined" &&
    Object.prototype.hasOwnProperty.call(HTMLElement.prototype, "popover")
  );
}

function fecharPopover(elemento: HTMLElement | null) {
  if (elemento?.hidePopover && elemento.matches(":popover-open")) {
    elemento.hidePopover();
  }
}

interface NavbarProps {
  /** Já há texto publicado no blog? */
  showBlog: boolean;
}

/*
 * Os dois menus (o do celular e o da conta) são `popover="auto"` abertos pelo
 * próprio botão (`popovertarget`). O navegador fecha ao tocar fora, com Esc e
 * com o Voltar do Android, e devolve o foco ao botão. Na camada superior o
 * popover não ocupa lugar na página, então:
 *  - o menu do celular fica preso logo abaixo da barra, e um espaçador no
 *    cabeçalho, com a altura dele, empurra o conteúdo como antes;
 *  - o menu da conta é posicionado a partir do grupo de botões da conta.
 * O HTML do servidor já abre a navegação pública sem JavaScript. Em navegador
 * sem popover vale o caminho antigo, com estado, depois da hidratação.
 */
export default function Navbar({ showBlog }: NavbarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const usaPopover = useSyncExternalStore(
    semAssinatura,
    navegadorTemPopover,
    () => true,
  );

  // Rota em que cada menu foi aberto: ao mudar de rota, o menu conta como fechado.
  const [menuAbertoEm, setMenuAbertoEm] = useState<string | null>(null);
  const [contaAbertaEm, setContaAbertaEm] = useState<string | null>(null);
  const [sessionUser, setSessionUser] = useState<AuthUser | null>(null);
  const menuOpen = menuAbertoEm === pathname;
  const accountMenuOpen = contaAbertaEm === pathname;

  const accountMenuRef = useRef<HTMLDivElement>(null);
  const barraRef = useRef<HTMLDivElement>(null);
  const menuPopoverRef = useRef<HTMLElement>(null);
  const contaPopoverRef = useRef<HTMLDivElement>(null);
  const espacadorRef = useRef<HTMLDivElement>(null);
  const botaoMenuRef = useRef<HTMLButtonElement>(null);
  const botaoContaRef = useRef<HTMLButtonElement>(null);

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

  // Caminho sem popover: Esc devolve o foco e o clique fora fecha o menu.
  useEffect(() => {
    if (usaPopover || (!menuOpen && !accountMenuOpen)) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        if (accountMenuOpen) botaoContaRef.current?.focus();
        else botaoMenuRef.current?.focus();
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
      if (
        !menuPopoverRef.current?.contains(event.target as Node) &&
        !botaoMenuRef.current?.contains(event.target as Node)
      ) {
        setMenuAbertoEm(null);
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
      menu.style.setProperty("--fim-barra", `${barra.getBoundingClientRect().bottom}px`);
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

  function aoAlternarMenu(event: ToggleEvent<HTMLElement>) {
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

  async function handleLogoutAll() {
    fecharPopover(contaPopoverRef.current);
    fecharPopover(menuPopoverRef.current);
    setContaAbertaEm(null);
    setMenuAbertoEm(null);
    await logoutAllSessions().catch(() => undefined);
    setSessionUser(null);
    router.push("/entrar");
    router.refresh();
  }

  const activeLinks = sessionUser
    ? ROLE_NAV_LINKS[sessionUser.role]
    : publicNavLinks(showBlog);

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
        onClick={handleLogout}
        className="mt-2 w-full px-1 py-2 text-left font-display text-base font-medium text-fisica underline-offset-4 hover:underline"
      >
        Sair da conta
      </button>
      <button
        type="button"
        onClick={handleLogoutAll}
        className="w-full px-1 py-1.5 text-left text-sm font-medium text-secondary underline-offset-4 hover:text-fisica hover:underline"
      >
        Sair de todos os aparelhos
      </button>
    </>
  ) : null;

  const nomeNavegacao = sessionUser
    ? `Navegação do perfil ${ROLE_LABELS[sessionUser.role]}`
    : "Navegação principal";

  const menuDoCelular = (
    <nav
      id="menu-mobile"
      ref={menuPopoverRef}
      popover={usaPopover ? "auto" : undefined}
      hidden={!usaPopover && !menuOpen}
      onBeforeToggle={aoAlternarMenu}
      aria-label={`${nomeNavegacao}, menu compacto`}
      className="menu-movel surgir border-t border-secondary/20 bg-surface px-4 py-4 text-text sm:px-6 lg:hidden"
    >
      <ul className="flex flex-col">
        {activeLinks.map((item) => {
          const isActive = pathname === item.href;
          return (
            <li key={item.href}>
              <NavigationLink
                href={item.href}
                antecipaAoAparecer
                mostraCarregando
                // Em outra página, o menu fica aberto com o indicador até a
                // página nova chegar e fecha sozinho na troca de rota.
                onClick={isActive ? fecharMenu : undefined}
                aria-current={isActive ? "page" : undefined}
                className={`-mx-1 block rounded-tr-xl px-2 py-3 font-display text-lg font-medium underline-offset-8 transition-colors hover:text-secondary active:bg-alternative/60 ${
                  isActive
                    ? "text-secondary underline decoration-2"
                    : "text-text"
                }`}
              >
                {rotuloDoMenu(item)}
              </NavigationLink>
            </li>
          );
        })}
        <li className="mt-3 border-t border-secondary/20 pt-4 sm:hidden">
          {sessionUser ? (
            <div className="space-y-2">
              <NavigationLink
                href="/painel"
                onClick={fecharMenu}
                className="botao botao-principal w-full"
              >
                {ROLE_LABELS[sessionUser.role]}
              </NavigationLink>
              <button
                type="button"
                onClick={handleLogout}
                className="block w-full px-1 py-2 text-center font-display text-base font-medium text-fisica underline-offset-4 hover:underline"
              >
                Sair da conta
              </button>
              <button
                type="button"
                onClick={handleLogoutAll}
                className="block w-full px-1 py-1.5 text-center text-sm font-medium text-secondary underline-offset-4 hover:text-fisica hover:underline"
              >
                Sair de todos os aparelhos
              </button>
            </div>
          ) : (
            <NavigationLink
              href="/entrar"
              onClick={fecharMenu}
              className="botao botao-principal w-full"
            >
              Entrar
            </NavigationLink>
          )}
        </li>
      </ul>
    </nav>
  );

  return (
    <header
      className="sticky top-0 z-50 w-full border-b border-secondary/15 bg-surface"
      onBlur={(event) => {
        // Tab para o conteúdo não deve deixar o foco escondido atrás do menu.
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) {
          fecharMenu();
          fecharPopover(contaPopoverRef.current);
          setContaAbertaEm(null);
        }
      }}
    >
      <div
        ref={barraRef}
        className="mx-auto flex max-w-[calc(var(--container-pagina)+6rem)] items-center justify-between gap-3 px-4 py-3 sm:px-6 sm:py-4 lg:px-12"
      >
        <NavigationLink
          href="/"
          className="flex min-h-11 min-w-0 items-center transition-opacity hover:opacity-80"
          aria-label="Projeto Axioma, voltar ao início"
        >
          <Image
            src="/brand/axioma-wordmark.svg"
            alt="Axioma"
            width={161}
            height={32}
            preload
            className="h-auto w-[min(36vw,8.75rem)] sm:w-[10.0625rem] lg:max-xl:w-36"
          />
        </NavigationLink>

        <nav
          aria-label={nomeNavegacao}
          className="hidden items-center gap-4 lg:flex xl:gap-7"
        >
          {activeLinks.map((item) => {
            const isActive = pathname === item.href;
            return (
              <NavigationLink
                key={item.href}
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                className="link-menu whitespace-nowrap text-[1.0625rem]"
              >
                {rotuloDoMenu(item)}
              </NavigationLink>
            );
          })}
        </nav>

        <div className="flex shrink-0 items-center gap-3 xl:gap-4">
          <a
            href={EDITION_CONFIG.impaTechUrl}
            target="_blank"
            rel="noopener noreferrer"
            aria-label="IMPA Tech, abrir o site em nova aba"
            className="inline-flex min-h-11 items-center transition-opacity hover:opacity-70"
          >
            {/* Logo oficial, baixado de impatech.edu.br (tema do site institucional). */}
            <Image
              src="/brand/impatech-logo-oficial.png"
              alt=""
              width={370}
              height={50}
              sizes="(max-width: 639px) 29vw, 148px"
              className="h-auto w-[min(29vw,7.4rem)] sm:w-[9.25rem] lg:max-xl:w-32"
            />
          </a>

          {sessionUser ? (
            <div
              ref={accountMenuRef}
              className="relative hidden items-stretch sm:inline-flex"
            >
              <NavigationLink
                href="/painel"
                className="botao botao-principal botao-pequeno"
              >
                {ROLE_LABELS[sessionUser.role]}
              </NavigationLink>
              <button
                ref={botaoContaRef}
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
                aria-controls="menu-conta"
                aria-label="Opções da conta"
                className="inline-flex min-h-11 min-w-11 items-center justify-center border-l border-white/30 bg-secondary text-white transition-colors hover:bg-text"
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

              {/* Na camada superior, topo e direita vêm do grupo da conta. */}
              <div
                ref={contaPopoverRef}
                id="menu-conta"
                popover={usaPopover ? "auto" : undefined}
                hidden={!usaPopover && !accountMenuOpen}
                onBeforeToggle={aoAlternarConta}
                role="group"
                aria-label="Opções da conta"
                className={`painel mt-2 max-h-[calc(100dvh-5rem)] w-64 overflow-auto p-4 text-text max-sm:hidden ${
                  usaPopover
                    ? "fixed bottom-auto left-auto h-auto"
                    : "absolute right-0 top-full z-50"
                }`}
              >
                {conteudoDaConta}
              </div>
            </div>
          ) : (
            <NavigationLink
              href="/entrar"
              className="botao botao-principal botao-pequeno hidden sm:inline-flex"
            >
              Entrar
            </NavigationLink>
          )}

          <button
            ref={botaoMenuRef}
            type="button"
            onClick={
              usaPopover
                ? undefined
                : () =>
                    setMenuAbertoEm((atual) =>
                      atual === pathname ? null : pathname,
                    )
            }
            popoverTarget={usaPopover ? "menu-mobile" : undefined}
            aria-expanded={menuOpen}
            aria-controls="menu-mobile"
            aria-label="Menu de navegação"
            className="botao-menu inline-flex h-11 w-11 items-center justify-center rounded-tr-[0.95rem] border-2 border-secondary text-secondary transition-colors hover:bg-secondary hover:text-white lg:hidden"
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              className="h-5 w-5"
            >
              <path className="abrir" d="M4 7h16M4 12h16M4 17h16" />
              <path className="fechar" d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </div>
      </div>

      {menuDoCelular}
      {usaPopover && (
        // Ocupa no cabeçalho a altura do menu aberto, como o menu fazia antes.
        <div ref={espacadorRef} aria-hidden="true" className="lg:hidden" />
      )}
    </header>
  );
}
