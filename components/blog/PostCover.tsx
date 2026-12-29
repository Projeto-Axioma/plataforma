import type { BlogArea } from "@/lib/blog";
import { COVER_COLUMNS, COVER_ROWS, coverTurns } from "@/lib/post-cover";

/** Fundo e as duas cores das peças, que se alternam como em um tabuleiro. */
const COLORS: Record<BlogArea, { ground: string; pieces: [string, string] }> = {
  matematica: {
    ground: "bg-matematica",
    pieces: ["fill-primary", "fill-secondary"],
  },
  computacao: {
    ground: "bg-computacao",
    pieces: ["fill-alternative", "fill-secondary"],
  },
  dados: { ground: "bg-dados", pieces: ["fill-fisica", "fill-secondary"] },
  fisica: { ground: "bg-fisica", pieces: ["fill-alternative", "fill-dados"] },
};

interface PostCoverProps {
  slug: string;
  area: BlogArea;
  /**
   * Tamanho e proporção. A largura tem sempre quatro peças; a altura mostra três em `4/3` e
   * duas em `2/1`.
   */
  className: string;
}

/** Capa de um texto: quartos de círculo do logo, na cor da área e girados pelo endereço. */
export default function PostCover({ slug, area, className }: PostCoverProps) {
  const { ground, pieces } = COLORS[area];
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox={`0 0 ${COVER_COLUMNS} ${COVER_ROWS}`}
      preserveAspectRatio="xMinYMin slice"
      className={`w-full ${ground} ${className}`}
    >
      {coverTurns(slug).map((turn, index) => {
        const column = index % COVER_COLUMNS;
        const row = Math.floor(index / COVER_COLUMNS);
        return (
          <path
            key={index}
            d="M0 1A1 1 0 0 1 1 0V1Z"
            transform={`translate(${column} ${row}) rotate(${turn} 0.5 0.5)`}
            className={pieces[(column + row) % 2]}
          />
        );
      })}
    </svg>
  );
}
