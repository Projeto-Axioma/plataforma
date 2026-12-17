import type { MediaAccent } from "@/types";

export interface AccentStyle {
  solidBg: string;
  softBg: string;
  border: string;
  badge: string;
  dot: string;
  shapePrimary: string;
  shapeSecondary: string;
}

export const ACCENT_STYLES: Record<MediaAccent, AccentStyle> = {
  primary: {
    solidBg: "bg-primary",
    softBg: "bg-primary/10",
    border: "border-primary/35",
    badge: "bg-primary/15 text-secondary border-primary/30",
    dot: "bg-primary",
    shapePrimary: "bg-primary/25",
    shapeSecondary: "bg-alternative/75",
  },
  secondary: {
    solidBg: "bg-secondary",
    softBg: "bg-secondary/10",
    border: "border-secondary/30",
    badge: "bg-secondary/12 text-secondary border-secondary/25",
    dot: "bg-secondary",
    shapePrimary: "bg-secondary/20",
    shapeSecondary: "bg-primary/25",
  },
  computacao: {
    solidBg: "bg-computacao",
    softBg: "bg-computacao/10",
    border: "border-computacao/35",
    badge: "bg-computacao/15 text-secondary border-computacao/30",
    dot: "bg-computacao",
    shapePrimary: "bg-computacao/25",
    shapeSecondary: "bg-alternative/70",
  },
  dados: {
    solidBg: "bg-dados",
    softBg: "bg-dados/12",
    border: "border-dados/40",
    badge: "bg-dados/20 text-text border-dados/40",
    dot: "bg-dados",
    shapePrimary: "bg-dados/25",
    shapeSecondary: "bg-primary/20",
  },
  fisica: {
    solidBg: "bg-fisica",
    softBg: "bg-fisica/10",
    border: "border-fisica/30",
    badge: "bg-fisica/12 text-fisica border-fisica/30",
    dot: "bg-fisica",
    shapePrimary: "bg-fisica/20",
    shapeSecondary: "bg-dados/25",
  },
};
