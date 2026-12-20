// URL pública do site. Defina NEXT_PUBLIC_SITE_URL quando houver domínio próprio
// (por exemplo, https://axioma.impatech.edu.br).
export const SITE_URL = (
  process.env.NEXT_PUBLIC_SITE_URL || "https://axioma-impatech.vercel.app"
).replace(/\/$/, "");
