// Tipos de `import x from "arquivo.svg"`. O next-env.d.ts também os traz, mas ele é gerado
// pelo Next e não vai para o git: sem esta linha, o tsc falha em um clone novo.
/// <reference types="next/image-types/global" />
