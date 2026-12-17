import type { Metadata } from "next";
import Link from "next/link";
import Footer from "@/components/Footer";
import { EDITION_CONFIG } from "@/config/edition";

export const metadata: Metadata = {
  title: "Entrar — Projeto Axioma",
  description:
    "Acesso à área de estudantes, candidatos, equipe, coordenação e supervisão do Projeto Axioma no IMPA Tech.",
};

const ACCESS_PROFILES = [
  {
    id: "equipe",
    eyebrow: "Login institucional",
    title: "Equipe, coordenação e supervisão",
    description:
      "Acesso com Google OAuth vinculado ao e-mail institucional (@impatech.edu.br) para chamada presencial, notas, tarefas, horas de extensão e dashboards.",
    actionLabel: "Entrar com Google",
    buttonHint: "Disponível na Fase 2",
  },
  {
    id: "estudantes",
    eyebrow: "Conta da plataforma",
    title: "Estudantes e candidatos",
    description:
      "Acesso para inscrição no processo seletivo, confirmação de matrícula, consulta individual de notas e frequência, materiais da turma e check-in por QR.",
    actionLabel: "Acessar área do aluno",
    buttonHint: "Disponível na Fase 2",
  },
];

export default function EntrarPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background px-4 py-12 text-text sm:px-6 lg:py-20">
        <div className="mx-auto max-w-4xl">
          <Link
            href="/"
            className="inline-flex items-center gap-2 font-mono text-xs font-medium text-secondary/80 transition-colors hover:text-primary"
          >
            <span aria-hidden="true">←</span>
            Voltar ao início
          </Link>

          <p className="mt-6 font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Área autenticada · {EDITION_CONFIG.editionLabel}
          </p>
          <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-secondary sm:text-5xl">
            Acesso à plataforma
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-text/80 sm:text-lg">
            As áreas internas e de alunos serão ativadas na{" "}
            <strong className="font-semibold text-secondary">Fase 2</strong>,
            junto com a API em FastAPI, o banco PostgreSQL e a autenticação
            institucional do IMPA Tech.
          </p>

          <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-2">
            {ACCESS_PROFILES.map((profile) => (
              <section
                key={profile.id}
                className="flex flex-col justify-between rounded-2xl border border-secondary/15 bg-surface p-6 shadow-sm sm:p-7"
              >
                <div>
                  <p className="font-mono text-xs font-medium uppercase tracking-wider text-primary">
                    {profile.eyebrow}
                  </p>
                  <h2 className="mt-2 font-display text-xl font-bold text-secondary">
                    {profile.title}
                  </h2>
                  <p className="mt-3 text-sm leading-relaxed text-text/80 sm:text-base">
                    {profile.description}
                  </p>
                </div>

                <div className="mt-6 border-t border-secondary/10 pt-5">
                  <button
                    type="button"
                    disabled
                    aria-disabled="true"
                    className="w-full cursor-not-allowed rounded-lg border border-secondary/20 bg-background px-4 py-2.5 text-sm font-semibold text-secondary/65"
                  >
                    {profile.actionLabel} · {profile.buttonHint}
                  </button>
                </div>
              </section>
            ))}
          </div>

          <p className="mt-8 text-sm text-text/75">
            Dúvidas sobre acesso ou matrículas? Escreva para{" "}
            <a
              href={`mailto:${EDITION_CONFIG.email}`}
              className="font-mono font-semibold text-secondary underline decoration-primary decoration-2 underline-offset-4 hover:text-primary"
            >
              {EDITION_CONFIG.email}
            </a>
            .
          </p>
        </div>
      </main>
      <Footer />
    </>
  );
}
