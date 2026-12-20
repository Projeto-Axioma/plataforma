import Carousel from "@/components/Carousel";
import EditorialMediaFrame from "@/components/EditorialMediaFrame";
import NavigationLink from "@/components/NavigationLink";
import Peca from "@/components/Peca";
import { EDITION_CONFIG } from "@/config/edition";
import { MEDIA_SLOTS_BY_ID } from "@/config/media";
import { COURSES_CATALOG } from "@/data/courses";

function foto(id: "carousel-1" | "carousel-2" | "carousel-3") {
  return (
    <EditorialMediaFrame
      slot={MEDIA_SLOTS_BY_ID[id]}
      aspectClass="aspect-[4/3]"
      sizes="(max-width: 767px) 94vw, 50vw"
      compact
    />
  );
}

function Cursos() {
  const longos = COURSES_CATALOG.filter(
    (curso) => curso.modality === "extensivo",
  );
  const minicursos = COURSES_CATALOG.length - longos.length;
  return (
    <ul className="grid grid-cols-2 gap-4 font-display text-xl font-medium sm:text-2xl">
      <li className="flex flex-col justify-center border-t-2 border-secondary py-4">
        <span className="text-6xl font-semibold text-secondary sm:text-8xl">
          {longos.length}
        </span>
        Cursos longos
      </li>
      <li className="flex flex-col justify-center border-t-2 border-fisica py-4">
        <span className="text-6xl font-semibold text-fisica sm:text-8xl">
          {minicursos}
        </span>
        Minicursos
      </li>
    </ul>
  );
}

function Orientacao() {
  return (
    <dl className="painel-escuro space-y-5 p-6 sm:p-8">
      <div>
        <dt className="text-alternative">Orientação</dt>
        <dd className="font-display text-2xl font-medium sm:text-3xl">
          {EDITION_CONFIG.coordination.orientation}
        </dd>
      </div>
      <div>
        <dt className="text-alternative">Consultoria científica</dt>
        <dd className="font-display text-2xl font-medium sm:text-3xl">
          {EDITION_CONFIG.coordination.scientificConsultancy}
        </dd>
      </div>
    </dl>
  );
}

const DESTAQUES = [
  {
    titulo: "Por que a solução funciona?",
    texto:
      "Nas aulas, você aprende um conceito, testa ideias em grupo e explica cada passo da solução de um problema. Assim começa uma demonstração matemática.",
    imagem: foto("carousel-1"),
    link: "Conhecer o projeto",
    href: "/sobre",
  },
  {
    titulo: "O que você pode estudar",
    texto:
      "Nos cursos longos, você estuda Álgebra, Análise ou Probabilidade e Cálculo. Os minicursos exploram temas independentes, de provas matemáticas a planos projetivos.",
    imagem: <Cursos />,
    link: `Ver os ${COURSES_CATALOG.length} cursos`,
    href: "/catalogo",
  },
  {
    titulo: "Um sábado no IMPA Tech",
    texto:
      "As turmas se encontram no Porto Maravalley, no bairro de Santo Cristo. No campus, estudantes de escolas públicas e particulares convivem com a comunidade universitária.",
    imagem: foto("carousel-2"),
    link: "Ver quem pode participar",
    href: "/#para-quem",
  },
  {
    titulo: "Quem acompanha as turmas",
    texto:
      "Estudantes do Bacharelado em Matemática para Tecnologia e Inovação do IMPA Tech dão as aulas e ajudam nas listas de exercícios, nos testes e nas apresentações.",
    imagem: <Orientacao />,
    link: "Entender a seleção",
    href: "/selecao",
  },
  {
    titulo: "Sua vez de ir ao quadro",
    texto:
      "No fim do ciclo, estudantes apresentam o que aprenderam nos minicursos e discutem os resultados com colegas, professores e monitores.",
    imagem: foto("carousel-3"),
    link: "Ver galeria",
    href: "/#galeria",
  },
];

export default function FeaturedCarousel() {
  // O navegador recebe o conteúdo pronto, sem o catálogo ou os dados de mídia.
  const slides = DESTAQUES.map(({ titulo, texto, imagem, href, link }) => ({
    titulo,
    conteudo: (
      <div className="grid items-center gap-6 md:grid-cols-2 md:gap-10 xl:gap-16">
        {imagem}
        <div>
          <h3 className="font-display text-3xl font-semibold leading-tight tracking-tight lg:text-4xl">
            {titulo}
          </h3>
          <p className="mt-3 max-w-[50ch] text-lg leading-normal lg:mt-4 lg:text-xl">
            {texto}
          </p>
          <NavigationLink
            href={href}
            className="link-texto mt-4 inline-flex min-h-11 items-center gap-2 text-lg"
          >
            <Peca forma="quarto" className="size-4 shrink-0" />
            {link}
          </NavigationLink>
        </div>
      </div>
    ),
  }));

  return <Carousel slides={slides} />;
}
