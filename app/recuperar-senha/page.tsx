import type { Metadata } from "next";
import Link from "next/link";
import Footer from "@/components/Footer";
import ResetPasswordForm from "@/components/ResetPasswordForm";

export const metadata: Metadata = {
  title: "Recuperar senha — Projeto Axioma",
  description: "Solicite um token e redefina sua senha de acesso ao Projeto Axioma.",
};

export default function RecuperarSenhaPage() {
  return (
    <>
      <main
        id="conteudo-principal"
        className="flex-1 bg-background px-4 py-12 text-text sm:px-6 lg:py-20"
      >
        <div className="mx-auto max-w-xl">
          <Link
            href="/entrar"
            className="inline-flex items-center gap-2 font-mono text-xs font-medium text-secondary/80 transition-colors hover:text-primary"
          >
            <span aria-hidden="true">←</span>
            Voltar para Entrar
          </Link>

          <p className="mt-6 font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Segurança da conta
          </p>
          <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-4xl">
            Recuperar senha
          </h1>
          <p className="mt-3 text-base leading-relaxed text-text/80">
            Solicite o token de recuperação vinculado ao seu e-mail e defina uma
            nova senha para continuar usando a plataforma.
          </p>

          <div className="mt-8">
            <ResetPasswordForm />
          </div>
        </div>
      </main>
      <Footer />
    </>
  );
}
