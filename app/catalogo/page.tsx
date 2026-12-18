import type { Metadata } from "next";
import CourseCatalog from "@/components/CourseCatalog";
import Footer from "@/components/Footer";
import { getCourseCatalog } from "@/lib/courses";

export const metadata: Metadata = {
  title: "Cursos — Projeto Axioma",
  description:
    "Cursos longos e minicursos de matemática oferecidos pelo Projeto Axioma no IMPA Tech.",
};

export default function CatalogoPage() {
  const catalog = getCourseCatalog();

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <CourseCatalog catalog={catalog} />
      </main>
      <Footer />
    </>
  );
}
