import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // O eslint-config-next 16.5 exige eslint-plugin-react-hooks 7.1, que passou a apontar o
  // padrão "carregar dados ao montar" (useEffect que chama uma função com setState) em 14
  // componentes. Não é falha de segurança nem de execução; fica como aviso para a atualização
  // de segurança do Next não obrigar a reescrever 14 telas. Reavaliar quando os painéis
  // passarem a carregar dados fora de efeitos.
  {
    rules: {
      "react-hooks/set-state-in-effect": "warn",
    },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
]);

export default eslintConfig;
