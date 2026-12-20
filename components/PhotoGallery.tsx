import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";
import type { MediaSlotId } from "@/types";

const GALERIA: MediaSlotId[] = ["gallery-1", "gallery-2", "gallery-3", "gallery-4"];

export default function PhotoGallery() {
  const fotos = GALERIA.map((id) => MEDIA_SLOTS_BY_ID[id]).filter((foto) => foto.src);
  if (!fotos.length) return null;

  // A foto 2 é quadrada e a 3, panorâmica. Mantém a mesma altura sem cortar o quadro.
  const dupla = fotos.length === 2 && fotos[0].id === "gallery-2" && fotos[1].id === "gallery-3";

  return (
    <section id="galeria" className="px-4 pb-12 sm:px-6 lg:px-12 lg:pb-20">
      <div className="mx-auto max-w-pagina border-t border-secondary/30 pt-10 lg:pt-12">
        <h2 className="font-display text-4xl font-semibold tracking-tight sm:text-5xl">
          O Axioma em sala de aula
        </h2>
        <div
          className={`mt-8 grid gap-7 ${dupla ? "md:grid-cols-[5fr_7fr]" : "md:grid-cols-2"}`}
        >
          {fotos.map((foto, i) => {
            const sozinha = i % 2 === 0 && i === fotos.length - 1;
            const recorte = dupla
              ? i === 0 ? "aspect-[5/4]" : "aspect-[7/4]"
              : "aspect-[3/2]";
            return (
              <EditorialMediaFrame
                key={foto.id}
                slot={foto}
                className={sozinha ? "w-full max-w-4xl md:col-span-2" : ""}
                aspectClass={recorte}
                sizes={sozinha ? "min(100vw, 56rem)" : "(max-width: 767px) 100vw, 50vw"}
              />
            );
          })}
        </div>
      </div>
    </section>
  );
}
