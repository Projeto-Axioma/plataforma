#!/usr/bin/env python3
"""Kill switch da Plataforma Axioma: contenção de emergência direto no banco de dados.

O que faz, em qualquer combinação:

- revoga todas as chaves de API/MCP (`axm_`), ou só as de um usuário;
- invalida todas as sessões abertas, ou só as de um usuário;
- põe a API em modo somente leitura (`read_only`) ou manutenção (`maintenance`),
  e volta ao normal (`off`).

Fala direto com o banco (não depende de a API estar no ar nem de uma sessão de ADM) e
é idempotente: rodar de novo não causa erro. Sem a frase de confirmação, nada é
alterado: o script só mostra o que faria.

Uso (a partir da raiz do repositório):

    # ver o estado atual, sem alterar nada
    uv run --project api python scripts/kill_switch.py --status

    # simular (não altera nada)
    uv run --project api python scripts/kill_switch.py --tudo --modo read_only

    # executar de fato
    uv run --project api python scripts/kill_switch.py --tudo --modo read_only \\
        --motivo "chave vazada em repositório público" --confirmar "EU CONFIRMO"

    # só um usuário
    uv run --project api python scripts/kill_switch.py --revogar-chaves \\
        --invalidar-sessoes --usuario pessoa@impatech.edu.br --confirmar "EU CONFIRMO"

O banco vem de `--database-url` ou da variável `DATABASE_URL` (a mesma da API no Render).
Passo a passo completo: docs/seguranca/resposta-a-incidente.md.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.models.user import User  # noqa: E402
from app.services.incident import (  # noqa: E402
    KILL_SWITCH_CHANNEL,
    MAINTENANCE_MODES,
    invalidate_sessions,
    read_security_status,
    revoke_api_keys,
    set_maintenance_mode,
)

CONFIRMATION_PHRASE = "EU CONFIRMO"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_NOT_CONFIRMED = 2

Printer = Callable[[str], None]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kill_switch.py",
        description="Contenção de emergência da Plataforma Axioma (chaves, sessões e modo da API).",
    )
    parser.add_argument(
        "--status", action="store_true", help="mostra o estado atual e sai, sem alterar nada"
    )
    parser.add_argument(
        "--revogar-chaves", action="store_true", help="revoga as chaves de API/MCP ativas"
    )
    parser.add_argument(
        "--invalidar-sessoes", action="store_true", help="invalida as sessões já emitidas"
    )
    parser.add_argument(
        "--tudo",
        action="store_true",
        help="atalho para --revogar-chaves --invalidar-sessoes",
    )
    parser.add_argument(
        "--modo",
        choices=MAINTENANCE_MODES,
        help="modo da API: off (normal), read_only (recusa escrita), maintenance (recusa tudo)",
    )
    parser.add_argument(
        "--usuario",
        metavar="EMAIL",
        help="restringe chaves e sessões a este usuário (não se aplica a --modo)",
    )
    parser.add_argument(
        "--motivo",
        default="incidente de segurança",
        help="texto gravado na trilha de auditoria",
    )
    parser.add_argument(
        "--confirmar",
        metavar="FRASE",
        help=f'frase exata "{CONFIRMATION_PHRASE}"; sem ela o script apenas simula',
    )
    parser.add_argument(
        "--database-url",
        help="URL do banco; por padrão usa a variável de ambiente DATABASE_URL",
    )
    return parser


def normalize_database_url(url: str) -> str:
    """Mesma normalização da API: aceita postgres:// e postgresql:// (Neon, Render)."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def describe_database(url: str) -> str:
    """Identifica o banco sem mostrar usuário nem senha."""
    try:
        parsed = make_url(url)
    except Exception:  # noqa: BLE001 - qualquer URL inválida vira uma descrição neutra
        return "banco não identificado"
    host = parsed.host or "local"
    database = parsed.database or ""
    return f"{parsed.get_backend_name()}://{host}/{database}"


def _operator_label() -> str:
    try:
        operator = getpass.getuser()
    except Exception:  # noqa: BLE001 - ambiente sem usuário identificável
        operator = "desconhecido"
    return f"{KILL_SWITCH_CHANNEL}:{operator}"[:120]


def _plan_lines(args: argparse.Namespace) -> list[str]:
    scope = f"do usuário {args.usuario}" if args.usuario else "de TODOS os usuários"
    lines: list[str] = []
    if args.revogar_chaves:
        lines.append(f"revogar as chaves de API/MCP ativas {scope}")
    if args.invalidar_sessoes:
        lines.append(f"invalidar as sessões abertas {scope}")
    if args.modo:
        lines.append(f"pôr a API no modo '{args.modo}'")
    return lines


def _print_status(out: Printer, title: str, status: dict[str, object]) -> None:
    out(title)
    out(f"  modo da API ............ {status['maintenance_mode']}")
    out(f"  época das sessões ...... {status['session_epoch']}")
    out(f"  chaves de API ativas ... {status['active_api_keys']}")
    out(f"  chaves revogadas ....... {status['revoked_api_keys']}")
    out(f"  usuários ............... {status['users_total']}")
    if status.get("reason"):
        out(f"  último motivo .......... {status['reason']} ({status.get('updated_by')})")


async def run(
    argv: Sequence[str] | None = None,
    *,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    out: Printer = print,
    ask: Callable[[str], str] | None = None,
) -> int:
    """Executa o kill switch. `session_factory` e `ask` existem para os testes."""
    args = build_parser().parse_args(argv)
    if args.tudo:
        args.revogar_chaves = True
        args.invalidar_sessoes = True

    plan = _plan_lines(args)
    if not plan and not args.status:
        out("Nada a fazer: informe --status, --tudo, --revogar-chaves, --invalidar-sessoes")
        out("ou --modo. Use --help para ver as opções.")
        return EXIT_ERROR

    engine = None
    if session_factory is None:
        raw_url = args.database_url or os.environ.get("DATABASE_URL", "")
        if not raw_url:
            out("Informe o banco com --database-url ou com a variável DATABASE_URL.")
            return EXIT_ERROR
        database_url = normalize_database_url(raw_url.strip())
        out(f"Banco: {describe_database(database_url)}")
        engine = create_async_engine(database_url)
        session_factory = async_sessionmaker(
            bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
        )

    try:
        async with session_factory() as session:
            before = (await read_security_status(session)).as_dict()
            _print_status(out, "Estado atual:", before)
            if not plan:
                return EXIT_OK

            target_user_id = None
            if args.usuario:
                email = args.usuario.strip().lower()
                target_user_id = (
                    await session.execute(select(User.id).where(User.email == email))
                ).scalar_one_or_none()
                if target_user_id is None:
                    out(f"Usuário não encontrado: {email}. Nada foi alterado.")
                    return EXIT_ERROR

            out("")
            out("Ações planejadas:")
            for line in plan:
                out(f"  - {line}")

            confirmation = args.confirmar
            if confirmation is None and ask is not None:
                confirmation = ask(f'Digite "{CONFIRMATION_PHRASE}" para executar: ')
            elif confirmation is None and sys.stdin.isatty():
                confirmation = input(f'Digite "{CONFIRMATION_PHRASE}" para executar: ')
            if (confirmation or "").strip() != CONFIRMATION_PHRASE:
                out("")
                out("SIMULAÇÃO: confirmação ausente ou diferente. Nada foi alterado.")
                out(f'Para executar, repita o comando com --confirmar "{CONFIRMATION_PHRASE}".')
                return EXIT_NOT_CONFIRMED

            operator = _operator_label()
            out("")
            if args.revogar_chaves:
                revoked = await revoke_api_keys(
                    session,
                    user_id=target_user_id,
                    reason=args.motivo,
                    actor_label=operator,
                    channel=KILL_SWITCH_CHANNEL,
                )
                out(f"Chaves de API revogadas: {revoked}")
            if args.invalidar_sessoes:
                new_value = await invalidate_sessions(
                    session,
                    user_id=target_user_id,
                    reason=args.motivo,
                    actor_label=operator,
                    channel=KILL_SWITCH_CHANNEL,
                )
                label = "versão de sessão do usuário" if target_user_id else "época global"
                out(f"Sessões invalidadas (nova {label}: {new_value})")
            if args.modo:
                previous, current = await set_maintenance_mode(
                    session,
                    args.modo,
                    reason=args.motivo,
                    actor_label=operator,
                    channel=KILL_SWITCH_CHANNEL,
                )
                if previous == current:
                    out(f"Modo da API já era '{current}'")
                else:
                    out(f"Modo da API: '{previous}' -> '{current}'")
            await session.commit()

            after = (await read_security_status(session)).as_dict()
            out("")
            _print_status(out, "Estado final:", after)
            if args.modo and args.modo != "off":
                out("")
                out("A API aplica o novo modo em poucos segundos (SECURITY_STATE_CACHE_SECONDS).")
                out("Para voltar ao normal: --modo off com a mesma confirmação.")
            return EXIT_OK
    except SQLAlchemyError as exc:
        out("")
        out(f"ERRO de banco de dados: {type(exc).__name__}. Nada foi confirmado.")
        out("Confira a URL do banco e se a migration 0008_security_hardening foi aplicada")
        out("(`alembic upgrade head`). O plano B manual está em")
        out("docs/seguranca/resposta-a-incidente.md.")
        return EXIT_ERROR
    finally:
        if engine is not None:
            await engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    return asyncio.run(run(argv))


if __name__ == "__main__":
    raise SystemExit(main())
