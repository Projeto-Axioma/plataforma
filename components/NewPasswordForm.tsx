"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import PasswordInput from "@/components/PasswordInput";
import { ApiError, confirmPasswordReset } from "@/lib/api";
import { codeFromHash } from "@/lib/password-reset";

/** Senha nova de quem abriu o link recebido por e-mail. O código está no endereço. */
export default function NewPasswordForm() {
  const doneRef = useRef<HTMLDivElement>(null);
  const [password, setPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // O formulário sai da tela: leva o foco para o que entrou no lugar dele.
  useEffect(() => {
    if (done) doneRef.current?.focus();
  }, [done]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = codeFromHash(window.location.hash);
    if (!code) {
      setErrorMsg(
        "O endereço desta página está incompleto. Abra de novo o link que chegou no seu e-mail.",
      );
      return;
    }

    setErrorMsg(null);
    setSaving(true);
    try {
      await confirmPasswordReset({ token: code, new_password: password });
      setDone(true);
    } catch (error) {
      setErrorMsg(
        error instanceof ApiError
          ? error.message
          : "Não foi possível salvar a senha. Tente de novo.",
      );
    } finally {
      setSaving(false);
    }
  }

  if (done) {
    return (
      <div
        ref={doneRef}
        tabIndex={-1}
        role="status"
        className="rounded-tr-[2rem] border border-computacao/35 bg-computacao/10 p-6"
      >
        <p className="font-display text-lg font-semibold text-text">
          Senha atualizada.
        </p>
        <p className="mt-2 text-sm text-text">
          Você já pode entrar com a senha nova.
        </p>
        <Link
          href="/entrar"
          className="mt-4 inline-flex items-center gap-2 rounded-tl-[0.95rem] bg-secondary px-4 py-2 text-sm font-display font-medium text-white hover:bg-text"
        >
          Ir para o login
        </Link>
      </div>
    );
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
    >
      <label
        htmlFor="new-password"
        className="block text-sm font-semibold text-secondary"
      >
        Senha nova (mín. 8 caracteres)
      </label>
      <PasswordInput
        id="new-password"
        name="new-password"
        required
        minLength={8}
        autoComplete="new-password"
        enterKeyHint="done"
        value={password}
        onChange={setPassword}
        placeholder="••••••••"
      />

      {errorMsg && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMsg}
        </p>
      )}

      <button
        type="submit"
        disabled={saving}
        className="mt-5 w-full rounded-tl-[0.95rem] bg-secondary px-5 py-2.5 text-sm font-display font-medium text-white transition-colors hover:bg-text disabled:opacity-60"
      >
        {saving ? "Salvando..." : "Salvar senha"}
      </button>

      <p className="mt-5 text-sm leading-relaxed text-text">
        O link vale por dois dias e só pode ser usado uma vez. Se ele não
        funcionar mais,{" "}
        <Link
          href="/recuperar-senha"
          className="font-semibold text-secondary underline decoration-secondary decoration-2 underline-offset-4 hover:text-text"
        >
          peça outro
        </Link>
        .
      </p>
    </form>
  );
}
