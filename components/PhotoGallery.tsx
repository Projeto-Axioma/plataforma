import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import Friso from "@/components/Friso";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";
import type { MediaSlotId } from "@/types";

// Ordem e enquadramento de cada foto da galeria. Fotos sem arquivo (src: null)
// ficam de fora, e a grade se ajusta ao que sobrou.
const GALERIA: { id: MediaSlotId; aspect: string; sizes: string }[] = [
  { id: "gallery-1", aspect: "aspect-[4/3]", sizes: "(max-width: 1024px) 100vw, 58vw" },
  { id: "gallery-2", aspect: "aspect-square lg:aspect-[10/9]", sizes: "(max-width: 1024px) 100vw, 40vw" },
  { id: "gallery-3", aspect: "aspect-[3/2]", sizes: "(max-width: 1024px) 100vw, 48vw" },
  { id: "gallery-4", aspect: "aspect-[3/2]", sizes: "(max-width: 1024px) 100vw, 48vw" },
];

// Colunas (de 12) para cada quantidade de fotos, mantendo o ritmo 7/5 e 6/6.
const COLUNAS: Record<number, string[]> = {
  1: ["lg:col-span-12"],
  2: ["lg:col-span-7", "lg:col-span-5"],
  3: ["lg:col-span-7", "lg:col-span-5", "lg:col-span-12"],
  4: ["lg:col-span-7", "lg:col-span-5", "lg:col-span-6", "lg:col-span-6"],
};

export default function PhotoGallery() {
  const fotos = GALERIA.filter((item) => MEDIA_SLOTS_BY_ID[item.id]?.src);
  if (fotos.length === 0) return null;
  const colunas = COLUNAS[fotos.length];

  return (
    <section id="galeria" className="px-4 py-14 sm:px-6 lg:px-12 lg:py-20">
      <div className="mx-auto max-w-pagina">
        <Friso variante={3} />
        <h2 className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
          Registros das turmas e atividades
        </h2>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
          Momentos das aulas presenciais, discussões no quadro, apresentações
          finais e encerramentos de ciclo no IMPA Tech.
        </p>

        <div className="mt-12 grid grid-cols-1 gap-x-8 gap-y-10 lg:grid-cols-12">
          {fotos.map((item, i) => (
            <div key={item.id} className={colunas[i]}>
              <EditorialMediaFrame
                slot={MEDIA_SLOTS_BY_ID[item.id]}
                aspectClass={item.aspect}
                sizes={item.sizes}
              />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
