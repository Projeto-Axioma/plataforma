import { revalidatePath } from "next/cache";
import { NextResponse, type NextRequest } from "next/server";

/** Páginas que o painel pode mandar refazer, com os textos e as imagens do blog. */
const ALLOWED_PATH = /^\/(equipe|selecao|postulado(\/(imagens\/)?[a-z0-9-]+)?)?$/;

/** O site inteiro, para quando o blog entra no menu ou sai dele. */
const WHOLE_SITE = "/*";

function resolveServerApiOrigin(): string {
  const configured =
    process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL;
  if (configured) return configured.replace(/\/+$/, "");
  if (process.env.NODE_ENV === "production") return "";
  return "http://localhost:5001";
}

export async function POST(request: NextRequest) {
  // Defesa contra CSRF além do SameSite do cookie: navegadores informam de onde a
  // requisição partiu, e só o próprio site pode chamar esta rota. Clientes que não
  // são navegadores não enviam o cabeçalho e seguem dependendo da sessão de ADM.
  const fetchSite = request.headers.get("sec-fetch-site");
  if (fetchSite && fetchSite !== "same-origin") {
    return NextResponse.json(
      { detail: "Origem não permitida." },
      { status: 403 },
    );
  }

  const cookie = request.headers.get("cookie");
  if (!cookie) {
    return NextResponse.json(
      { detail: "Autenticação necessária." },
      { status: 401 },
    );
  }

  const apiOrigin = resolveServerApiOrigin();
  if (!apiOrigin) {
    return NextResponse.json(
      { detail: "API não configurada neste ambiente." },
      { status: 503 },
    );
  }

  try {
    const response = await fetch(`${apiOrigin}/api/v1/auth/me`, {
      headers: { cookie, accept: "application/json" },
      cache: "no-store",
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) {
      return NextResponse.json(
        { detail: "Acesso restrito a administradores." },
        { status: 403 },
      );
    }
    const data = (await response.json()) as { user?: { role?: string } };
    if (data.user?.role !== "ADM") {
      return NextResponse.json(
        { detail: "Acesso restrito a administradores." },
        { status: 403 },
      );
    }
  } catch {
    return NextResponse.json(
      { detail: "Não foi possível validar a sessão na API." },
      { status: 403 },
    );
  }

  let requestedPaths: unknown;
  try {
    const body = (await request.json()) as { paths?: unknown };
    requestedPaths = body?.paths;
  } catch {
    requestedPaths = undefined;
  }

  const revalidated = Array.isArray(requestedPaths)
    ? Array.from(
        new Set(
          requestedPaths.filter(
            (item): item is string =>
              typeof item === "string" &&
              (item === WHOLE_SITE || ALLOWED_PATH.test(item)),
          ),
        ),
      )
    : ["/equipe"];

  for (const path of revalidated) {
    if (path === WHOLE_SITE) revalidatePath("/", "layout");
    else revalidatePath(path);
  }

  return NextResponse.json({ revalidated }, { status: 200 });
}
