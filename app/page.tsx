import DeOndeVem from "@/components/DeOndeVem";
import Eligibility from "@/components/Eligibility";
import FeaturedCarousel from "@/components/FeaturedCarousel";
import Footer from "@/components/Footer";
import Frase from "@/components/Frase";
import Hero from "@/components/Hero";
import HowItWorks from "@/components/HowItWorks";
import PhotoGallery from "@/components/PhotoGallery";
import { getActivePublicEdition } from "@/lib/edition";

export const revalidate = 60;

// Sobre, Catálogo, Equipe, Seleção e Contato têm página própria (ver o menu).
export default async function Home() {
  const edition = await getActivePublicEdition();

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <Hero edition={edition} />
        <HowItWorks />
        <FeaturedCarousel />
        <Eligibility edition={edition} />
        <DeOndeVem />
        <Frase />
        <PhotoGallery />
      </main>
      <Footer />
    </>
  );
}
