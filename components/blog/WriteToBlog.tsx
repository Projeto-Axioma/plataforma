import { EDITION_CONFIG } from "@/config/edition";

/** Convite no fim das páginas do blog. */
export default function WriteToBlog() {
  return (
    <p className="mt-16 max-w-[44rem] border-t-2 border-secondary pt-6 text-[1.0625rem] leading-relaxed">
      Quer escrever para o Postulado ou encontrou um erro em um texto? Mande um
      e-mail para{" "}
      <a
        href={`mailto:${EDITION_CONFIG.email}`}
        className="link-texto break-words"
      >
        {EDITION_CONFIG.email}
      </a>
      .
    </p>
  );
}
