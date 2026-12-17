import About from "@/components/About";
import Contact from "@/components/Contact";
import CourseCatalog from "@/components/CourseCatalog";
import Eligibility from "@/components/Eligibility";
import FeaturedCarousel from "@/components/FeaturedCarousel";
import Footer from "@/components/Footer";
import Hero from "@/components/Hero";
import HowItWorks from "@/components/HowItWorks";
import PhotoGallery from "@/components/PhotoGallery";
import Reveal from "@/components/Reveal";
import Selection from "@/components/Selection";
import { getCourseCatalog } from "@/lib/courses";

export default function Home() {
  const catalog = getCourseCatalog();

  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <Hero />
        <Reveal>
          <FeaturedCarousel />
        </Reveal>
        <Reveal>
          <About />
        </Reveal>
        <Reveal>
          <HowItWorks />
        </Reveal>
        <Reveal>
          <Eligibility />
        </Reveal>
        <Reveal>
          <CourseCatalog catalog={catalog} />
        </Reveal>
        <Reveal>
          <PhotoGallery />
        </Reveal>
        <Reveal>
          <Selection />
        </Reveal>
        <Reveal>
          <Contact />
        </Reveal>
      </main>
      <Footer />
    </>
  );
}
