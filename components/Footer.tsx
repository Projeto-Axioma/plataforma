import Image from "next/image";
import Link from "next/link";
import RodapeAssentado from "@/components/RodapeAssentado";
import { EDITION_CONFIG } from "@/config/edition";

const FOOTER_LINKS = [
  { label: "Sobre", href: "/sobre" },
  { label: "Cursos", href: "/catalogo" },
  { label: "Equipe", href: "/equipe" },
  { label: "Seleção", href: "/selecao" },
  { label: "Contato", href: "/contato" },
  { label: "Privacidade", href: "/privacidade" },
  { label: "Como funciona", href: "/#como-funciona" },
  { label: "Destaques", href: "/#destaques" },
  { label: "Galeria", href: "/#galeria" },
];

export default function Footer() {
  return (
    <RodapeAssentado className="bg-background px-4 pb-10 pt-14 text-text sm:px-6 lg:px-12">
      <div className="mx-auto max-w-pagina">
        <div className="flex flex-col justify-between gap-10 md:flex-row md:items-start">
          <div>
            <Link
              href="/"
              aria-label="Projeto Axioma, voltar ao início"
              className="inline-flex transition-opacity hover:opacity-80"
            >
              <Image
                src="/brand/axioma-wordmark.svg"
                alt="Axioma"
                width={201}
                height={40}
                className="h-10 w-auto"
              />
            </Link>
            <p className="mt-4 max-w-xs text-base leading-relaxed text-text">
              Projeto de extensão do IMPA Tech. {EDITION_CONFIG.editionLabel}.
            </p>
          </div>

          <nav aria-label="Links do rodapé">
            <ul className="grid grid-cols-2 gap-x-10 gap-y-2.5 sm:grid-cols-4">
              {FOOTER_LINKS.map((link) => (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    className="link-menu text-[1.0625rem]"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>

        <div className="mt-12 flex flex-col justify-between gap-3 border-t border-secondary/30 pt-6 text-base text-text sm:flex-row sm:items-center">
          <p>
            © {EDITION_CONFIG.copyrightYear} Projeto Axioma,{" "}
            <a
              href={EDITION_CONFIG.impaTechUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="link-texto"
            >
              IMPA Tech
            </a>
          </p>
          <p>
            {EDITION_CONFIG.location.street},{" "}
            {EDITION_CONFIG.location.neighborhood},{" "}
            {EDITION_CONFIG.location.cityState}
          </p>
        </div>
      </div>
    </RodapeAssentado>
  );
}
