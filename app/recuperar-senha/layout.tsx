import Link from "next/link";
import Footer from "@/components/Footer";

/** Moldura comum do pedido do link e da criação da senha nova. */
export default function RecuperarSenhaLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-surface px-4 py-12 text-text sm:px-6 lg:px-12 lg:py-20"
      >
        <div className="mx-auto max-w-xl">
          <Link
            href="/entrar"
            className="inline-flex items-center gap-2 text-sm font-medium text-secondary transition-colors hover:text-text"
          >
            Voltar para Entrar
          </Link>

          <p className="mt-6 text-sm font-medium text-secondary">
            Segurança da conta
          </p>
          {children}
        </div>
      </main>
      <Footer />
    </>
  );
}
