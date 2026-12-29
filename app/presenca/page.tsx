import type { Metadata } from "next";
import PhoneCheckin from "@/components/attendance/PhoneCheckin";

export const metadata: Metadata = {
  title: "Presença — Projeto Axioma",
  description: "Página que o QR Code da sala abre no celular do aluno.",
  robots: { index: false, follow: false },
};

export default function PresencaPage() {
  return (
    <main id="conteudo-principal" className="flex-1 bg-surface text-text">
      <PhoneCheckin />
    </main>
  );
}
