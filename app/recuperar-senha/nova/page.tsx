import type { Metadata } from "next";
import NewPasswordForm from "@/components/NewPasswordForm";

export const metadata: Metadata = {
  title: "Criar senha nova — Projeto Axioma",
  description: "Crie uma senha nova para a sua conta no Projeto Axioma.",
};

export default function NovaSenhaPage() {
  return (
    <>
      <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-text sm:text-4xl">
        Criar senha nova
      </h1>
      <p className="mt-3 text-base leading-relaxed text-text">
        Escolha a senha que você vai usar para entrar no site daqui em diante.
      </p>

      <div className="mt-8">
        <NewPasswordForm />
      </div>
    </>
  );
}
