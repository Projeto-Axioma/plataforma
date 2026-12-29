import { getServerApiOrigin } from "@/lib/edition";
import { isUuid } from "@/lib/uuid";

/*
 * Imagens dos textos do blog. O site guarda cada uma na primeira visita, e ela continua
 * guardada de um deploy para o outro: a API não precisa estar acordada para a página aparecer
 * inteira. Quando um texto sai do ar, o painel manda descartar as dele (app/api/revalidate).
 */
export const dynamic = "force-static";
export const revalidate = 3600;
// A API pode levar quase um minuto para acordar.
export const maxDuration = 60;

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  const { id } = await params;
  const apiOrigin = getServerApiOrigin();
  const missing = new Response(null, { status: 404 });
  if (!apiOrigin || !isUuid(id)) return missing;

  const response = await fetch(`${apiOrigin}/api/v1/blog/images/${id}`, {
    next: { revalidate },
    signal: AbortSignal.timeout(55_000),
  });
  if (response.status === 404) return missing;
  if (!response.ok) throw new Error(`Imagem: a API respondeu ${response.status}`);
  return new Response(await response.arrayBuffer(), {
    headers: {
      "Content-Type": "image/jpeg",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
