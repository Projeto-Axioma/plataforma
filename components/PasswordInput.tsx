"use client";

import { useState } from "react";

type PasswordInputProps = {
  id: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: "current-password" | "new-password";
  placeholder?: string;
  required?: boolean;
  minLength?: number;
  enterKeyHint?: "next" | "done" | "go";
};

/**
 * Campo de senha com botão "Mostrar"/"Ocultar" dentro, à direita. O botão é
 * de texto (sem ícone), `type="button"` para nunca enviar o formulário, e fica
 * na altura inteira do campo, que reserva espaço à direita para o texto
 * digitado não passar por baixo dele. O foco não é movido ao alternar: quem usa
 * teclado continua no botão e quem usa leitor de tela ouve o novo estado.
 */
export default function PasswordInput({
  id,
  name,
  value,
  onChange,
  autoComplete,
  placeholder,
  required,
  minLength,
  enterKeyHint,
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="relative mt-1.5">
      <input
        id={id}
        name={name}
        type={visible ? "text" : "password"}
        required={required}
        minLength={minLength}
        autoComplete={autoComplete}
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint={enterKeyHint}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        className="w-full rounded-tr-[0.95rem] border border-secondary/20 bg-surface py-2.5 pl-3.5 pr-[5.25rem] text-base text-text placeholder:text-secondary/45 focus:border-secondary"
      />
      <button
        type="button"
        onClick={() => setVisible((atual) => !atual)}
        aria-controls={id}
        aria-label={visible ? "Ocultar senha" : "Mostrar senha"}
        className="absolute inset-y-px right-px flex items-center px-3.5 font-display text-sm font-medium text-secondary underline decoration-secondary/40 underline-offset-4 hover:text-text"
      >
        {visible ? "Ocultar" : "Mostrar"}
      </button>
    </div>
  );
}
