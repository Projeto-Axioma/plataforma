import { courseAnchor } from "@/lib/schedule";
import type { CourseItem, MinicoursePeriod } from "@/types";

interface Grupo {
  period?: MinicoursePeriod;
  courses: CourseItem[];
}

export default function CourseIndex({ grupos }: { grupos: Grupo[] }) {
  return (
    <nav aria-label="Índice de cursos" className="mt-6">
      <details className="border-y border-secondary/30 open:pb-6">
        <summary
          id="indice-cursos"
          className="cursor-pointer py-4 font-display text-xl font-medium text-secondary underline-offset-4 hover:underline"
        >
          Ir direto a um curso
        </summary>
        <div className="mt-3 grid gap-6 md:grid-cols-[0.8fr_1fr_1fr] lg:gap-10">
          {grupos.map(({ period, courses }) => (
            <div key={period?.id ?? "longos"}>
              <h2 className="font-display text-xl font-semibold">
                {period ? `Minicursos do ${period.title}` : "Cursos longos"}
              </h2>
              <ul className="mt-2">
                {courses.map((course) => (
                  <li key={course.slug}>
                    <a
                      href={`#${courseAnchor(course.slug, period)}`}
                      className="link-texto inline-flex min-h-11 items-center py-1.5 text-[1.0625rem]"
                    >
                      {course.title}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </details>
    </nav>
  );
}
