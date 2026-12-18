import type { Metadata } from "next";
import Footer from "@/components/Footer";
import AttendanceStaffWorkspace from "@/components/academic/AttendanceStaffWorkspace";

export const metadata: Metadata = {
  title: "Chamada e QR Rotativo — Projeto Axioma",
  description:
    "Chamada rápida 1-toque, geração de QR Code rotativo e alerta automático de faltas.",
};

export default function PainelChamadaPage() {
  return (
    <>
      <main id="conteudo-principal" className="flex-1 bg-background text-text">
        <AttendanceStaffWorkspace />
      </main>
      <Footer />
    </>
  );
}
