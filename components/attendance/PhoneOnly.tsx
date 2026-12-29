"use client";

import { useEffect, useState, type ReactNode } from "react";
import { phoneSupport, type PhoneSupport } from "@/lib/checkin";

const WHAT_TO_DO: Record<Exclude<PhoneSupport, "ok">, string> = {
  computador:
    "Abra esta página no celular que você leva para a aula. É por ele que a presença é marcada.",
  navegador:
    "Este navegador não consegue marcar presença. Leia o QR Code da sala com a câmera do celular, para a página abrir no navegador principal. Se não der certo, a equipe marca sua presença à mão.",
  sem_bloqueio:
    "Para marcar presença, o celular precisa ter bloqueio de tela: digital, rosto, desenho ou senha. Ative um deles nas configurações do aparelho ou peça à equipe para marcar sua presença à mão.",
};

/** O que só funciona no celular do aluno. Em outro aparelho, diz o que fazer. */
export default function PhoneOnly({ children }: { children: ReactNode }) {
  const [support, setSupport] = useState<PhoneSupport | null>(null);

  useEffect(() => {
    phoneSupport().then(setSupport);
  }, []);

  if (!support) return null;
  if (support !== "ok") {
    return (
      <p className="aviso aviso-atencao text-base">{WHAT_TO_DO[support]}</p>
    );
  }
  return children;
}
