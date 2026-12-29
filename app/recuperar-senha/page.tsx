import type { Metadata } from "next";
import PasswordResetRequestForm from "@/components/PasswordResetRequestForm";

export const metadata: Metadata = {
  title: "Recuperar senha — Projeto Axioma",
  description: "Peça um link para criar uma senha nova no Projeto Axioma.",
};

export default function RecuperarSenhaPage() {
  return (
    <>
      <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-text sm:text-4xl">
        Recuperar senha
      </h1>
      <p className="mt-3 text-base leading-relaxed text-text">
        Informe o e-mail da sua conta. A equipe do Axioma vai mandar para ele um
        link para você criar uma senha nova.
      </p>

      <div className="mt-8">
        <PasswordResetRequestForm />
      </div>
    </>
  );
}
