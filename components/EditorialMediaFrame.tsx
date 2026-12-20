import Image from "next/image";
import Peca from "@/components/Peca";
import type { MediaSlot } from "@/types";

interface EditorialMediaFrameProps {
  slot: Pick<MediaSlot, "src" | "alt" | "title" | "caption">;
  aspectClass?: string;
  priority?: boolean;
  sizes?: string;
  compact?: boolean;
  /** "gota": três cantos bem arredondados e um reto. "cheia": círculo com um canto reto. */
  forma?: "gota" | "cheia";
  /** Posição do recorte, em classes `object-*`. */
  objectClass?: string;
  /** Classes extras para a figura (por exemplo, altura cheia na linha). */
  className?: string;
}

export default function EditorialMediaFrame({
  slot,
  aspectClass = "aspect-[4/3]",
  priority = false,
  sizes = "(max-width: 768px) 100vw, 50vw",
  compact = false,
  forma = "gota",
  objectClass = "object-center",
  className = "",
}: EditorialMediaFrameProps) {
  // Recorte em gota: a foto ganha a forma de uma peça do logo, com um canto reto.
  const recorte =
    forma === "cheia"
      ? "rounded-full rounded-tr-none"
      : "rounded-[clamp(2rem,6vw,4.5rem)] rounded-tr-none";

  return (
    <figure className={`group flex flex-col ${className}`}>
      <div
        className={`relative w-full overflow-hidden bg-background ${recorte} ${aspectClass}`}
      >
        {slot.src ? (
          <Image
            src={slot.src}
            alt={slot.alt}
            fill
            sizes={sizes}
            priority={priority}
            className={`foto-aproxima object-cover ${objectClass}`}
          />
        ) : (
          <div className="flex h-full w-full flex-col justify-end gap-3 p-6 sm:p-8">
            <Peca forma="quarto" className="h-10 w-10 text-primary" />
            <p className="font-display text-lg font-semibold leading-snug text-text">
              {slot.title}
            </p>
            {!compact && (
              <p className="text-sm leading-relaxed text-text/80">
                {slot.caption}
              </p>
            )}
          </div>
        )}
      </div>
      {slot.src && !compact ? (
        <figcaption className="mt-3 text-sm leading-relaxed text-text/80">
          {slot.title}
        </figcaption>
      ) : (
        <figcaption className="sr-only">{slot.alt}</figcaption>
      )}
    </figure>
  );
}
