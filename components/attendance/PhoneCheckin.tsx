"use client";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import PhoneOnly from "@/components/attendance/PhoneOnly";
import Friso from "@/components/Friso";
import { ApiError, errorText, getSessionStatus } from "@/lib/api";
import {
  checkIn,
  followCheckin,
  phoneErrorText,
  registerThisPhone,
  scanRoomCode,
  waitWithNewPhone,
  type CheckinResult,
  type RoomScan,
} from "@/lib/checkin";
import {
  phoneIsRemembered,
  rememberPhone,
  savedStep,
  saveStep,
  type SavedStep,
} from "@/lib/checkin-memory";
import { useLive } from "@/lib/use-live";
import { useLoaded } from "@/lib/use-loaded";

type Step =
  | { name: "lendo" }
  | { name: "sem_codigo"; problem: string | null }
  | SavedStep;

/** Página que o QR da sala abre no celular do aluno. */
export default function PhoneCheckin() {
  const [step, setStep] = useState<Step>({ name: "lendo" });

  const goTo = useCallback((next: SavedStep) => {
    saveStep(next);
    setStep(next);
  }, []);

  const startOver = useCallback((problem: string | null) => {
    saveStep(null);
    setStep({ name: "sem_codigo", problem });
  }, []);

  useEffect(() => {
    let active = true;

    async function readAddress() {
      const code = window.location.hash.slice(1);
      if (!code) {
        const saved = savedStep();
        if (saved) setStep(saved);
        else startOver(null);
        return;
      }
      try {
        const scan = await scanRoomCode(code);
        if (active) goTo({ name: "lido", scan });
      } catch (error) {
        if (active) startOver(errorText(error));
      }
      // O código só valia por segundos. Fora do endereço, recarregar não o repete.
      if (active) {
        window.history.replaceState(null, "", window.location.pathname);
      }
    }

    readAddress();
    // Ler outro QR com a página aberta só troca o fim do endereço.
    window.addEventListener("hashchange", readAddress);
    return () => {
      active = false;
      window.removeEventListener("hashchange", readAddress);
    };
  }, [goTo, startOver]);

  function handleResult(result: CheckinResult) {
    goTo({ name: "marcado", result });
  }

  switch (step.name) {
    case "lendo":
      return (
        <CheckinPage title="Presença">
          <p role="status">Lendo o código da sala...</p>
        </CheckinPage>
      );
    case "sem_codigo":
      return (
        <CheckinPage title="Presença">
          {step.problem && (
            <p role="alert" className="aviso aviso-erro text-base">
              {step.problem}
            </p>
          )}
          <p>
            Aponte a câmera do celular para o QR Code que está na tela da sala.
            A página da aula abre sozinha.
          </p>
          <p>
            <Link href="/painel/presenca" className="link-texto">
              Ver minha frequência
            </Link>
          </p>
        </CheckinPage>
      );
    case "lido":
      return <RoomCheckin scan={step.scan} onResult={handleResult} />;
    case "marcado":
      return step.result.status === "aguardando" ? (
        <WaitingForTeam
          result={step.result}
          onResult={handleResult}
          onEnd={startOver}
        />
      ) : (
        <Present result={step.result} />
      );
  }
}

function CheckinPage({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="mx-auto max-w-xl px-4 pb-16 pt-8 sm:px-6 sm:pt-12">
      <Friso variante={2} />
      <h1 className="mt-5 font-display text-4xl font-semibold leading-[1.08] tracking-tight text-text [overflow-wrap:break-word] sm:text-5xl">
        {title}
      </h1>
      <div className="mt-5 space-y-5 text-lg leading-relaxed text-text">
        {children}
      </div>
    </div>
  );
}

/** Leu o QR: confirma a presença ou, na primeira vez, cadastra o celular. */
function RoomCheckin({
  scan,
  onResult,
}: {
  scan: RoomScan;
  onResult: (result: CheckinResult) => void;
}) {
  const [remembered] = useState(phoneIsRemembered);
  const { data: session } = useLoaded(getSessionStatus);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function run(action: () => Promise<CheckinResult>) {
    setBusy(true);
    setProblem(null);
    try {
      onResult(await action());
    } catch (error) {
      setProblem(phoneErrorText(error));
      setBusy(false);
    }
  }

  function handleConfirm() {
    run(async () => {
      const result = await checkIn(scan);
      rememberPhone();
      return result;
    });
  }

  function handleRegister() {
    run(async () => {
      await registerThisPhone();
      rememberPhone();
      return waitWithNewPhone(scan);
    });
  }

  const confirmButton = (
    <button
      type="button"
      disabled={busy}
      onClick={handleConfirm}
      className={
        remembered ? "botao botao-principal w-full" : "botao botao-contorno w-full"
      }
    >
      Confirmar presença
    </button>
  );
  const registerClass = remembered
    ? "botao botao-contorno w-full"
    : "botao botao-principal w-full";
  const registerButton = session?.authenticated ? (
    <button
      type="button"
      disabled={busy}
      onClick={handleRegister}
      className={registerClass}
    >
      Cadastrar este celular
    </button>
  ) : (
    <Link href="/entrar?para=presenca" className={registerClass}>
      Entrar na conta e cadastrar
    </Link>
  );

  return (
    <CheckinPage title={scan.course_name}>
      <p>{scan.topic}</p>
      <PhoneOnly>
        {problem && (
          <p role="alert" className="aviso aviso-erro text-base">
            {problem}
          </p>
        )}
        {remembered ? (
          <>
            {confirmButton}
            <p className="text-base">
              O celular vai pedir a digital, o rosto ou a senha da tela. Nada
              disso chega ao site.
            </p>
            <div className="space-y-3 border-t border-secondary/20 pt-5 text-base">
              <p>Este não é o celular que você cadastrou?</p>
              {registerButton}
            </div>
          </>
        ) : (
          <>
            <p>
              É a primeira vez com este celular? Faça o cadastro agora. Nas
              próximas aulas, você lê o QR Code e confirma com a digital, o
              rosto ou a senha da tela, que não chegam ao site.
            </p>
            {registerButton}
            <div className="space-y-3 border-t border-secondary/20 pt-5 text-base">
              <p>Já cadastrou este celular?</p>
              {confirmButton}
            </div>
          </>
        )}
      </PhoneOnly>
    </CheckinPage>
  );
}

/** Celular novo: a presença entra quando a equipe o confirmar. */
function WaitingForTeam({
  result,
  onResult,
  onEnd,
}: {
  result: CheckinResult;
  onResult: (result: CheckinResult) => void;
  onEnd: (problem: string) => void;
}) {
  const refresh = useCallback(async () => {
    try {
      const latest = await followCheckin(result.receipt);
      if (latest.status === "presente") onResult(latest);
    } catch (error) {
      // Uma falha da rede ou do servidor passa. As outras são a resposta da equipe.
      if (
        error instanceof ApiError &&
        error.status >= 400 &&
        error.status < 500
      ) {
        onEnd(error.message);
      }
    }
    return false;
  }, [result.receipt, onResult, onEnd]);
  useLive(refresh, true);

  return (
    <CheckinPage title={result.student_name}>
      <p className="font-display text-2xl font-medium leading-snug text-secondary">
        Mostre esta tela à equipe.
      </p>
      <p role="status">
        Sua presença em {result.course_name} entra quando alguém da equipe
        confirmar que este celular é seu. Deixe a página aberta: ela avisa
        sozinha.
      </p>
    </CheckinPage>
  );
}

function Present({ result }: { result: CheckinResult }) {
  return (
    <CheckinPage title="Presença confirmada">
      <div role="status" className="painel-escuro flex items-center gap-5 p-6">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
          className="h-12 w-12 shrink-0 text-alternative"
        >
          <path d="M4 12.5l5.2 5.2L20 7" />
        </svg>
        <div className="min-w-0 [overflow-wrap:break-word]">
          <p className="font-display text-2xl font-semibold leading-snug">
            {result.student_name}
          </p>
          <p className="mt-1 text-base text-alternative">
            {result.course_name}
          </p>
        </div>
      </div>
      <p>
        <Link href="/painel/presenca" className="link-texto">
          Ver minha frequência
        </Link>
      </p>
    </CheckinPage>
  );
}
