import Image from "next/image";
import Link from "next/link";
import { EDITION_CONFIG } from "@/config/edition";

const FOOTER_LINKS = [
  { label: "Sobre", href: "/#sobre" },
  { label: "Destaques", href: "/#destaques" },
  { label: "Como funciona", href: "/#como-funciona" },
  { label: "Catálogo", href: "/#catalogo" },
  { label: "Galeria", href: "/#galeria" },
  { label: "Equipe", href: "/equipe" },
  { label: "Seleção", href: "/#selecao" },
  { label: "Contato", href: "/#contato" },
];

export default function Footer() {
  return (
    <footer className="border-t border-secondary/20 bg-secondary px-4 py-12 text-white sm:px-6">
      <div className="mx-auto max-w-6xl">
        <div className="flex flex-col justify-between gap-8 border-b border-white/15 pb-8 md:flex-row md:items-center">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-background p-1.5">
              <Image
                src="/brand/axioma-simbolo.png"
                alt="Símbolo do Projeto Axioma"
                width={44}
                height={21}
                className="h-5 w-auto"
              />
            </div>
            <div>
              <p className="font-display text-base font-bold text-white">
                Projeto Axioma
              </p>
              <p className="text-xs text-alternative/90">
                Extensão acadêmica do IMPA Tech · {EDITION_CONFIG.editionLabel}
              </p>
            </div>
          </div>

          <nav
            aria-label="Links do rodapé"
            className="flex flex-wrap gap-x-5 gap-y-2"
          >
            {FOOTER_LINKS.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="text-sm text-white/80 transition-colors hover:text-alternative"
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>

        <div className="mt-6 flex flex-col justify-between gap-3 text-xs text-white/75 sm:flex-row sm:items-center">
          <p>
            © {EDITION_CONFIG.copyrightYear} Projeto Axioma —{" "}
            <a
              href={EDITION_CONFIG.impaTechUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-alternative underline decoration-primary underline-offset-4 hover:text-white"
            >
              IMPA Tech
            </a>
          </p>
          <p>
            {EDITION_CONFIG.location.street},{" "}
            {EDITION_CONFIG.location.neighborhood} —{" "}
            {EDITION_CONFIG.location.cityState}
          </p>
        </div>
      </div>
    </footer>
  );
}
