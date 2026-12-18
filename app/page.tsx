import Eligibility from "@/components/Eligibility";
import FeaturedCarousel from "@/components/FeaturedCarousel";
import Footer from "@/components/Footer";
import Hero from "@/components/Hero";
import HowItWorks from "@/components/HowItWorks";
import PhotoGallery from "@/components/PhotoGallery";

// Sobre, Catálogo, Equipe, Seleção e Contato têm página própria (ver o menu).
export default function Home() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-surface text-text">
        <Hero />
        <FeaturedCarousel />
        <HowItWorks />
        <Eligibility />
        <PhotoGallery />
      </main>
      <Footer />
    </>
  );
}
