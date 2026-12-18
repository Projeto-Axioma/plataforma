import type { Metadata } from "next";
import { Suspense } from "react";
import Footer from "@/components/Footer";
import StudentAttendanceWorkspace from "@/components/academic/StudentAttendanceWorkspace";

export const metadata: Metadata = {
  title: "Check-in QR e Frequência — Projeto Axioma",
  description:
    "Registro de presença por QR Code rotativo e acompanhamento da régua de 75%.",
};

export default function PainelPresencaPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <Suspense
          fallback={
            <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
              <p className="font-mono text-sm text-secondary/80">
                Carregando check-in de presença...
              </p>
            </div>
          }
        >
          <StudentAttendanceWorkspace />
        </Suspense>
      </main>
      <Footer />
    </>
  );
}
