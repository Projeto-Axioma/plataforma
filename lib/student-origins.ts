import { unstable_cache } from "next/cache";
import type { StudentOrigins } from "@/lib/api";
import { getServerApiOrigin, PUBLIC_EDITION_REVALIDATE_SECONDS } from "@/lib/edition";

/** Guarda a última resposta boa, como as edições: a API fora do ar não tira o mapa do site. */
const fetchStudentOrigins = unstable_cache(
  async (apiOrigin: string): Promise<StudentOrigins | null> => {
    const response = await fetch(`${apiOrigin}/api/v1/student-origins`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) throw new Error(`Origens: a API respondeu ${response.status}`);
    return response.json();
  },
  ["origem-dos-alunos"],
  { revalidate: PUBLIC_EDITION_REVALIDATE_SECONDS },
);

/** De onde vêm os alunos, ou `null` enquanto um ADM não registra o início das aulas. */
export async function getStudentOrigins(): Promise<StudentOrigins | null> {
  const apiOrigin = getServerApiOrigin();
  if (!apiOrigin) return null;
  try {
    return await fetchStudentOrigins(apiOrigin);
  } catch {
    return null;
  }
}
