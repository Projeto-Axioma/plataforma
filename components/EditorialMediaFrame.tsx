import Image from "next/image";
import { ACCENT_STYLES } from "@/lib/theme";
import type { MediaSlot } from "@/types";

interface EditorialMediaFrameProps {
  slot: MediaSlot;
  aspectClass?: string;
  priority?: boolean;
  sizes?: string;
  compact?: boolean;
}

export default function EditorialMediaFrame({
  slot,
  aspectClass = "aspect-[4/3]",
  priority = false,
  sizes = "(max-width: 768px) 100vw, 50vw",
  compact = false,
}: EditorialMediaFrameProps) {
  const accent = ACCENT_STYLES[slot.accent];

  return (
    <figure className="group flex flex-col">
      <div
        className={`relative w-full overflow-hidden rounded-2xl border border-secondary/15 bg-surface shadow-sm ${aspectClass}`}
      >
        {slot.src ? (
          <>
            <Image
              src={slot.src}
              alt={slot.alt}
              fill
              sizes={sizes}
              priority={priority}
              className="object-cover transition-transform duration-500 group-hover:scale-[1.02]"
            />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-secondary/85 via-secondary/40 to-transparent p-4 text-white">
              <p className="font-display text-sm font-semibold">{slot.title}</p>
            </div>
          </>
        ) : (
          <div className="relative flex h-full w-full flex-col justify-between overflow-hidden p-5 sm:p-6">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 opacity-35 [background-image:linear-gradient(to_right,rgba(51,92,103,0.07)_1px,transparent_1px),linear-gradient(to_bottom,rgba(51,92,103,0.07)_1px,transparent_1px)] [background-size:28px_28px]"
            />
            <div
              aria-hidden="true"
              className={`pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-bl-full transition-transform duration-500 group-hover:scale-105 ${accent.shapeSecondary}`}
            />
            <div
              aria-hidden="true"
              className={`pointer-events-none absolute -left-8 bottom-8 h-28 w-28 rounded-tr-full ${accent.shapePrimary}`}
            />
            <div
              aria-hidden="true"
              className="pointer-events-none absolute right-8 bottom-20 h-6 w-6 rounded-full bg-fisica/70"
            />

            <span className="relative z-10 font-mono text-[11px] uppercase tracking-wider text-secondary/55">
              {slot.slotCode}
            </span>

            <div className="relative z-10 mt-auto max-w-sm rounded-xl bg-background/85 px-4 py-3 backdrop-blur-sm">
              <h3 className="font-display text-sm font-bold leading-snug text-secondary sm:text-base">
                {slot.title}
              </h3>
              {!compact && (
                <p className="mt-1 text-xs leading-relaxed text-text/75 sm:text-sm">
                  {slot.caption}
                </p>
              )}
            </div>
          </div>
        )}
      </div>
      <figcaption className="sr-only">{slot.alt}</figcaption>
    </figure>
  );
}
