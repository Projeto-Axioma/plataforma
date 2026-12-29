import Link from "next/link";
import type { ReactNode } from "react";
import Friso from "@/components/Friso";
import { ROLE_LABELS } from "@/config/navigation";
import type { UserRole } from "@/lib/api";

/**
 * Peças comuns da área logada, na direção "Compasso" da parte pública:
 * mesma largura de página, o friso de peças no lugar do rótulo de seção,
 * título grande em Jost, avisos e botões com um só canto arredondado.
 */

interface PainelPaginaProps {
  children: ReactNode;
  /** Largura menor, para telas de aviso ou de uma coluna só. */
  estreita?: boolean;
}

export function PainelPagina({ children, estreita = false }: PainelPaginaProps) {
  return (
    <div
      className={`mx-auto px-4 pb-16 pt-10 sm:px-6 lg:px-12 lg:pb-24 lg:pt-14 ${
        estreita ? "max-w-4xl" : "max-w-pagina"
      }`}
    >
      {children}
    </div>
  );
}

interface CabecalhoPainelProps {
  titulo: ReactNode;
  descricao?: ReactNode;
  /** Perfil de quem está logado: mostra o link de volta à visão geral. */
  papel?: UserRole;
  /** Página de onde esta saiu, em telas de um item só. */
  acima?: { href: string; texto: string };
  /** Ações ou indicadores à direita do título. */
  direita?: ReactNode;
  /** Variante do friso (muda a ordem e as cores das peças). */
  friso?: number;
}

export function CabecalhoPainel({
  titulo,
  descricao,
  papel,
  acima,
  direita,
  friso = 0,
}: CabecalhoPainelProps) {
  return (
    <header className="mb-10 border-b-2 border-secondary pb-8">
      {papel ? (
        <p className="flex flex-wrap gap-x-6 gap-y-3 text-base">
          <Link href="/painel" className="link-texto">
            Visão geral ({ROLE_LABELS[papel]})
          </Link>
          {acima ? (
            <Link href={acima.href} className="link-texto">
              {acima.texto}
            </Link>
          ) : null}
        </p>
      ) : null}
      <div className="mt-8 flex flex-wrap items-end justify-between gap-6">
        <div className="min-w-0 max-w-4xl">
          <Friso variante={friso} />
          <h1 className="mt-6 font-display text-4xl font-semibold leading-[1.06] tracking-tight text-text [overflow-wrap:break-word] sm:text-5xl">
            {titulo}
          </h1>
          {descricao ? (
            <p className="mt-5 max-w-3xl text-lg leading-relaxed text-text">
              {descricao}
            </p>
          ) : null}
        </div>
        {direita ? <div className="max-w-full shrink-0">{direita}</div> : null}
      </div>
    </header>
  );
}

export function PainelCarregando({ texto }: { texto: string }) {
  return (
    <PainelPagina>
      <div role="status" aria-live="polite" className="flex items-center gap-4">
        <Friso variante={1} />
        <p className="text-base text-secondary">{texto}</p>
      </div>
    </PainelPagina>
  );
}

interface PainelAvisoSessaoProps {
  mensagem: string;
  /** Tentar de novo; sem ela o botão leva ao login. */
  aoTentar?: () => void;
}

export function PainelAvisoSessao({ mensagem, aoTentar }: PainelAvisoSessaoProps) {
  return (
    <PainelPagina estreita>
      <div role="alert" className="aviso aviso-atencao p-6 text-base">
        <p className="font-semibold">{mensagem}</p>
        <div className="mt-5 flex flex-wrap gap-3">
          {aoTentar ? (
            <button
              type="button"
              onClick={aoTentar}
              className="botao botao-principal botao-pequeno"
            >
              Tentar novamente
            </button>
          ) : null}
          <Link
            href="/entrar"
            className={`botao botao-pequeno ${
              aoTentar ? "botao-contorno" : "botao-principal"
            }`}
          >
            Ir para o login
          </Link>
        </div>
      </div>
    </PainelPagina>
  );
}

interface PainelRestritoProps {
  papel: UserRole;
  titulo: ReactNode;
  detalhe?: ReactNode;
}

export function PainelRestrito({ papel, titulo, detalhe }: PainelRestritoProps) {
  return (
    <PainelPagina estreita>
      <div className="cartao p-6 sm:p-8">
        <p className="text-base text-fisica">
          Acesso restrito ao seu perfil ({ROLE_LABELS[papel]})
        </p>
        <h1 className="mt-3 font-display text-3xl font-semibold leading-tight tracking-tight text-text">
          {titulo}
        </h1>
        {detalhe ? (
          <p className="mt-3 text-base leading-relaxed text-text">{detalhe}</p>
        ) : null}
        <Link
          href="/painel"
          className="botao botao-principal botao-pequeno mt-6"
        >
          Voltar ao seu painel
        </Link>
      </div>
    </PainelPagina>
  );
}

interface ParteCarregandoProps {
  /** Motivo de não ter carregado; sem ele, ainda está carregando. */
  erro: string | null;
  aoTentar: () => void;
}

/** Lugar de uma parte da tela que ainda não chegou, ou que não carregou. */
export function ParteCarregando({ erro, aoTentar }: ParteCarregandoProps) {
  if (!erro) {
    return (
      <p role="status" className="text-base text-secondary">
        Carregando...
      </p>
    );
  }
  return (
    <div role="alert" className="aviso aviso-erro">
      <p>{erro}</p>
      <button
        type="button"
        onClick={aoTentar}
        className="botao-mini botao-contorno mt-3"
      >
        Tentar de novo
      </button>
    </div>
  );
}
