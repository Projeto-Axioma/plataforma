import Image from "next/image";
import NavigationLink from "@/components/NavigationLink";
import RodapeAssentado from "@/components/RodapeAssentado";
import { EDITION_CONFIG } from "@/config/edition";
import { publicNavLinks } from "@/config/navigation";

const HOME_LINKS = [
  { label: "Como funciona", href: "/#como-funciona" },
  { label: "Quem pode participar", href: "/#para-quem" },
  { label: "Destaques", href: "/#destaques" },
  { label: "Galeria", href: "/#galeria" },
];

export default function FooterContent({ showBlog }: { showBlog: boolean }) {
  return (
    <RodapeAssentado className="border-t border-secondary/20 bg-background px-4 pb-8 pt-10 text-text sm:px-6 lg:px-12 lg:pt-14">
      <div className="mx-auto max-w-pagina">
        <div className="grid items-start gap-8 md:grid-cols-[2fr_3fr] lg:grid-cols-2">
          <div>
            <NavigationLink
              href="/"
              aria-label="Projeto Axioma, voltar ao início"
              className="inline-flex min-h-11 items-center transition-opacity hover:opacity-80"
            >
              <Image
                src="/brand/axioma-wordmark.svg"
                alt="Axioma"
                width={201}
                height={40}
                className="h-10 w-auto"
              />
            </NavigationLink>
            <p className="mt-4 max-w-xs text-base leading-relaxed text-text">
              Projeto de extensão do IMPA Tech. {EDITION_CONFIG.editionLabel}.
            </p>
          </div>

          <nav
            aria-label="Rodapé"
            className="grid grid-cols-[2fr_3fr] gap-x-5 lg:grid-cols-2"
          >
            {[publicNavLinks(showBlog), HOME_LINKS].map((links) => (
              <ul key={links[0].href}>
                {links.map((link) => (
                  <li key={link.href}>
                    <NavigationLink
                      href={link.href}
                      className="link-menu inline-flex min-h-11 items-center text-[1.0625rem]"
                    >
                      {link.label}
                    </NavigationLink>
                  </li>
                ))}
              </ul>
            ))}
          </nav>
        </div>

        <div className="mt-8 flex flex-col items-start justify-between gap-3 border-t border-secondary/30 pt-5 text-base lg:flex-row lg:items-center lg:gap-6">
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
          <p className="max-w-[60ch]">
            {EDITION_CONFIG.location.street},{" "}
            {EDITION_CONFIG.location.campus},{" "}
            {EDITION_CONFIG.location.neighborhood},{" "}
            {EDITION_CONFIG.location.cityState}
          </p>
          <NavigationLink
            href="/privacidade"
            className="link-texto inline-flex min-h-11 items-center"
          >
            Privacidade
          </NavigationLink>
        </div>
      </div>
    </RodapeAssentado>
  );
}
