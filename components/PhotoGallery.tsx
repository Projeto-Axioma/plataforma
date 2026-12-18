import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import Friso from "@/components/Friso";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";

export default function PhotoGallery() {
  return (
    <section id="galeria" className="px-4 py-14 sm:px-6 lg:px-12 lg:py-20">
      <div className="mx-auto max-w-pagina">
        <Friso variante={3} />
        <h2 className="mt-6 font-display text-4xl font-semibold tracking-tight text-text sm:text-5xl">
          Registros das turmas e atividades
        </h2>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-text">
          Momentos das aulas presenciais, discussões no quadro, apresentações
          finais e encerramentos de semestre no IMPA Tech.
        </p>

        <div className="mt-12 grid grid-cols-1 gap-x-8 gap-y-10 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <EditorialMediaFrame
              slot={MEDIA_SLOTS_BY_ID["gallery-1"]}
              aspectClass="aspect-[4/3]"
              sizes="(max-width: 1024px) 100vw, 58vw"
            />
          </div>

          <div className="lg:col-span-5">
            <EditorialMediaFrame
              slot={MEDIA_SLOTS_BY_ID["gallery-2"]}
              aspectClass="aspect-square lg:aspect-[10/9]"
              sizes="(max-width: 1024px) 100vw, 40vw"
            />
          </div>

          <div className="lg:col-span-6">
            <EditorialMediaFrame
              slot={MEDIA_SLOTS_BY_ID["gallery-3"]}
              aspectClass="aspect-[3/2]"
              sizes="(max-width: 1024px) 100vw, 48vw"
            />
          </div>

          <div className="lg:col-span-6">
            <EditorialMediaFrame
              slot={MEDIA_SLOTS_BY_ID["gallery-4"]}
              aspectClass="aspect-[3/2]"
              sizes="(max-width: 1024px) 100vw, 48vw"
            />
          </div>
        </div>
      </div>
    </section>
  );
}
