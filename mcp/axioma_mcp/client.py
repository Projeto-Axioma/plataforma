import ipaddress
import os
import re
import sys
import unicodedata
from typing import Any
from urllib.parse import urlsplit

import httpx

from axioma_mcp import __version__

_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "api", "host.docker.internal"})
_SAFE_PATH_SEGMENT = re.compile(r"[A-Za-z0-9_-]{1,64}")

# Variável que liberou, por escolha de quem configura, o uso de http:// fora da máquina local.
ENV_ALLOW_INSECURE_HTTP = "AXIOMA_ALLOW_INSECURE_HTTP"

_TRUE_VALUES = frozenset({"1", "true", "yes", "sim", "on"})
_FALSE_VALUES = frozenset({"", "0", "false", "no", "nao", "não", "off"})


def env_flag(name: str, *, unknown_means: bool) -> bool:
    """Lê uma variável de ambiente booleana.

    `unknown_means` define o que um valor fora das listas conhecidas (por exemplo
    `AXIOMA_MCP_READ_ONLY=ligado`) significa. Em uma trava de segurança, o erro de
    digitação tem de cair do lado seguro: quem liga um modo restritivo usa
    `unknown_means=True`; quem libera algo perigoso usa `unknown_means=False`.
    """
    raw = os.environ.get(name)
    if raw is None:
        return False
    value = raw.strip().lower()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    return unknown_means


def safe_path_segment(value: str, field_name: str) -> str:
    """Valida um identificador antes de colocá-lo no caminho ou na consulta de uma URL.

    Os identificadores chegam do modelo de linguagem, que pode ter sido induzido por
    texto malicioso lido em uma ferramenta. Sem esta checagem, um valor como
    `../../tasks` ou `x?y=1` mudaria a rota chamada com a chave do usuário.
    """
    cleaned = str(value).strip()
    if not _SAFE_PATH_SEGMENT.fullmatch(cleaned):
        raise ValueError(
            f"`{field_name}` inválido: use o identificador devolvido pela API "
            "(letras, números, hífen e sublinhado)."
        )
    return cleaned


def safe_optional_identifier(value: str | None, field_name: str) -> str | None:
    """Mesma validação de `safe_path_segment`, para parâmetros opcionais da consulta."""
    if value is None:
        return None
    return safe_path_segment(value, field_name)


def is_local_host(hostname: str) -> bool:
    """Diz se o nome é a própria máquina (ou o serviço `api` da rede do Docker Compose)."""
    host = hostname.strip().lower()
    if host in _LOCAL_HOSTS or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def check_transport_security(base_url: str, *, allow_insecure_http: bool) -> None:
    """Recusa `AXIOMA_API_URL` que mandaria a chave sem criptografia para outra máquina.

    Só `https://` é aceito para hosts remotos. `http://` vale para a máquina local; para
    qualquer outro host exige `AXIOMA_ALLOW_INSECURE_HTTP=1`, que ainda avisa em stderr.
    """
    try:
        parts = urlsplit(base_url)
        host = parts.hostname or ""
        _ = parts.port  # levanta ValueError se a porta for inválida
    except ValueError as exc:
        raise RuntimeError(
            "AXIOMA_API_URL inválido: informe uma URL completa, como https://api.exemplo.org."
        ) from exc
    if parts.scheme not in {"http", "https"} or not host:
        raise RuntimeError(
            "AXIOMA_API_URL inválido: informe uma URL completa começando com https://."
        )
    if parts.scheme == "http" and not is_local_host(host):
        if not allow_insecure_http:
            raise RuntimeError(
                "AXIOMA_API_URL usa http:// fora da máquina local: a chave de API "
                "trafegaria sem criptografia. Use https://. Só se a rede for realmente "
                f"confiável, defina {ENV_ALLOW_INSECURE_HTTP}=1."
            )
        # stderr: no transporte stdio, o stdout é reservado às mensagens do protocolo.
        print(
            f"AVISO axioma-mcp: {ENV_ALLOW_INSECURE_HTTP}=1 liberou http:// fora da máquina "
            "local; a chave de API trafega sem criptografia.",
            file=sys.stderr,
        )


def check_environment_transport() -> None:
    """Confere `AXIOMA_API_URL` do ambiente. O servidor usa isto ao iniciar, para a pessoa
    ver o erro de configuração na hora e não só na primeira ferramenta que o agente chamar."""
    base_url = os.environ.get("AXIOMA_API_URL", "http://localhost:5001").strip().rstrip("/")
    if not base_url:
        # Variável definida, mas vazia (ou só espaços ou "/"): antes o servidor subia e só
        # falhava na primeira ferramenta chamada.
        raise RuntimeError(
            "AXIOMA_API_URL está vazio: informe a URL da API (por exemplo, "
            "https://api.exemplo.org) ou remova a variável para usar http://localhost:5001."
        )
    check_transport_security(
        base_url,
        allow_insecure_http=env_flag(ENV_ALLOW_INSECURE_HTTP, unknown_means=False),
    )


# ---------------------------------------------------------------------------
# Saída das ferramentas: texto escrito por terceiros nunca chega ao agente como
# texto solto (injeção de prompt indireta, KEY-03).
# ---------------------------------------------------------------------------

#: Chave do objeto que embrulha todo texto livre devolvido.
CHAVE_TEXTO_NAO_CONFIAVEL = "texto_nao_confiavel"

#: Limite de caracteres dos campos curtos (título, nome, link) na saída.
LIMITE_CAMPO_CURTO = 500
#: Limite de `description` e `notes` quando a pessoa pede o texto completo (maior que o
#: máximo aceito pela API: 4.000 e 1.500).
LIMITE_CAMPO_LONGO = 4000

#: Campos de uma linha só, escritos por integrantes da equipe. `edition_title` (título da
#: edição em `listar_edicoes_e_turmas`; no dashboard a mesma informação vem em `title`),
#: `name` (nome da turma) e `course_name` (nome da turma nos resumos) saem de cadastros
#: feitos pela equipe, como os demais.
CAMPOS_TEXTO_CURTO = frozenset(
    {
        "title",
        "edition_title",
        "name",
        "course_name",
        "external_url",
        "full_name",
        "created_by_name",
        "member_name",
        "task_title",
    }
)
#: Campos de várias linhas. Ficam fora da resposta, salvo pedido explícito.
CAMPOS_TEXTO_LONGO = frozenset({"description", "notes"})

# Categorias Unicode removidas: controle (Cc), formato (Cf, inclui caracteres de largura
# zero, de direção e o bloco "tags" U+E0000, usado para esconder instruções), substituto
# (Cs), uso privado (Co) e não atribuído (Cn).
_CATEGORIAS_REMOVIDAS = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})
# Seletores de variação: não mudam o sentido do texto e servem para esconder dados.
_SELETORES_DE_VARIACAO = (
    range(0xFE00, 0xFE10),
    range(0xE0100, 0xE01F0),
    range(0x180B, 0x180E),
)
# Caracteres que não ocupam espaço visível mas não são de formato nem de controle.
_INVISIVEIS_AVULSOS = frozenset({0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0})


def _caractere_removivel(char: str) -> bool:
    if char.isspace():
        return False
    codigo = ord(char)
    if codigo in _INVISIVEIS_AVULSOS or any(codigo in faixa for faixa in _SELETORES_DE_VARIACAO):
        return True
    return unicodedata.category(char) in _CATEGORIAS_REMOVIDAS


def limpar_texto(valor: str, *, multilinha: bool = False) -> str:
    """Tira caracteres de controle e invisíveis e normaliza os espaços.

    Em uma linha só (padrão), qualquer sequência de espaços e quebras vira um espaço.
    Em várias linhas, as quebras ficam, com no máximo uma linha em branco seguida.
    """
    mantidos = "".join(char for char in valor if not _caractere_removivel(char))
    if not multilinha:
        return " ".join(mantidos.split())
    linhas = [" ".join(linha.split()) for linha in mantidos.splitlines()]
    texto = "\n".join(linhas)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def embrulhar_texto_nao_confiavel(
    valor: str,
    *,
    limite: int = LIMITE_CAMPO_CURTO,
    multilinha: bool = False,
) -> dict[str, Any]:
    """Limpa, trunca e embrulha um texto livre em `{"texto_nao_confiavel": "..."}`."""
    texto = limpar_texto(valor, multilinha=multilinha)
    if len(texto) <= limite:
        return {CHAVE_TEXTO_NAO_CONFIAVEL: texto}
    return {CHAVE_TEXTO_NAO_CONFIAVEL: texto[:limite].rstrip() + "…", "truncado": True}


def _campo_omitido(valor: str) -> dict[str, Any]:
    tamanho = len(limpar_texto(valor, multilinha=True))
    if tamanho == 0:
        return {CHAVE_TEXTO_NAO_CONFIAVEL: ""}
    return {"omitido": True, "caracteres": tamanho}


def higienizar_saida(dados: Any, *, texto_completo: bool = False) -> Any:
    """Prepara a resposta da API para ser entregue ao agente.

    - campos de texto livre curto viram `{"texto_nao_confiavel": "..."}` (limpos e com
      no máximo `LIMITE_CAMPO_CURTO` caracteres);
    - `description` e `notes` são omitidos (`{"omitido": true, "caracteres": N}`), a não
      ser que `texto_completo=True`; então vêm embrulhados, com até `LIMITE_CAMPO_LONGO`;
    - todo outro texto só perde caracteres de controle e invisíveis.
    """
    if isinstance(dados, dict):
        saida: dict[Any, Any] = {}
        for chave, valor in dados.items():
            if isinstance(valor, str) and isinstance(chave, str):
                if chave in CAMPOS_TEXTO_CURTO:
                    saida[chave] = embrulhar_texto_nao_confiavel(valor)
                    continue
                if chave in CAMPOS_TEXTO_LONGO:
                    saida[chave] = (
                        embrulhar_texto_nao_confiavel(
                            valor, limite=LIMITE_CAMPO_LONGO, multilinha=True
                        )
                        if texto_completo
                        else _campo_omitido(valor)
                    )
                    continue
            saida[chave] = higienizar_saida(valor, texto_completo=texto_completo)
        return saida
    if isinstance(dados, list):
        return [higienizar_saida(item, texto_completo=texto_completo) for item in dados]
    if isinstance(dados, str):
        return limpar_texto(dados)
    return dados


class AxiomaApiClient:
    """Cliente HTTP assíncrono que conecta o servidor MCP exclusivamente à API REST."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        transport: httpx.AsyncBaseTransport | None = None,
        allow_insecure_http: bool | None = None,
    ) -> None:
        cleaned_url = base_url.strip().rstrip("/")
        if not cleaned_url:
            raise RuntimeError("AXIOMA_API_URL não pode estar vazio.")
        cleaned_key = api_key.strip()
        if not cleaned_key:
            raise RuntimeError(
                "Configure a variável AXIOMA_API_KEY com a sua chave pessoal (axm_...)."
            )
        if allow_insecure_http is None:
            allow_insecure_http = env_flag(ENV_ALLOW_INSECURE_HTTP, unknown_means=False)
        check_transport_security(cleaned_url, allow_insecure_http=allow_insecure_http)
        self.base_url = cleaned_url
        self.api_key = cleaned_key
        self._transport = transport

    @classmethod
    def from_env(cls) -> "AxiomaApiClient":
        base_url = os.environ.get("AXIOMA_API_URL", "http://localhost:5001")
        api_key = os.environ.get("AXIOMA_API_KEY", "")
        return cls(base_url=base_url, api_key=api_key)

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        clean_params = {k: v for k, v in params.items() if v is not None} if params else None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            # Identifica o tráfego do agente no registro de uso da chave.
            "User-Agent": f"axioma-mcp/{__version__}",
        }
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=20.0,
            transport=self._transport,
            # Nunca seguir redirecionamentos: a chave não pode ser reenviada a outro host.
            follow_redirects=False,
        ) as http:
            response = await http.request(
                method=method.upper(),
                url=path,
                params=clean_params,
                json=json_body,
                headers=headers,
            )

        if response.status_code >= 400:
            detail: str
            try:
                payload = response.json()
            except ValueError:
                detail = response.text or response.reason_phrase
            else:
                # O corpo de erro costuma ser {"detail": ...}, mas um proxy ou um erro da
                # plataforma pode devolver uma lista, um texto ou null.
                if isinstance(payload, dict):
                    detail = str(payload.get("detail") or payload)
                else:
                    detail = str(payload) if payload else response.reason_phrase
            # A mensagem volta ao agente: sem caracteres de controle e com tamanho limitado.
            detail = limpar_texto(detail)[:LIMITE_CAMPO_CURTO]
            raise RuntimeError(f"Erro da API Axioma ({response.status_code}): {detail}")

        if not 200 <= response.status_code < 300:
            # Redirecionamento (3xx) não é seguido: a operação não foi feita, e dizer
            # "ok" faria o agente achar que uma escrita deu certo. O `Location` e o corpo
            # vêm de fora e ficam de fora da mensagem.
            raise RuntimeError(
                f"Erro da API Axioma ({response.status_code}): resposta inesperada "
                "(redirecionamento não é seguido). Confira AXIOMA_API_URL."
            )

        if response.status_code == 204 or not response.content:
            return {"status": "ok"}
        return response.json()

    async def get(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        return await self.request("GET", path, params=params)

    async def post(
        self,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        return await self.request("POST", path, json_body=json_body)

    async def patch(
        self,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        return await self.request("PATCH", path, json_body=json_body)
