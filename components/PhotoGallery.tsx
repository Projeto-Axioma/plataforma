import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";

export default function PhotoGallery() {
  return (
    <section
      id="galeria"
      className="border-b border-secondary/15 bg-background px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mx-auto max-w-6xl">
        <div className="max-w-2xl">
          <p className="font-mono text-xs font-medium uppercase tracking-widest text-primary">
            05 / Galeria &amp; registros
          </p>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Registros das turmas e atividades
          </h2>
          <p className="mt-3 text-base leading-relaxed text-text/80">
            Momentos das aulas presenciais, discussões no quadro, apresentações
            finais e encerramentos de semestre no IMPA Tech.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 lg:grid-cols-12">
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
