"use client";

import ApiKeysPanel from "@/components/ApiKeysPanel";
import PortalRoleGate from "@/components/PortalRoleGate";

export default function ApiKeysWorkspace() {
  return (
    <PortalRoleGate
      allowedRoles={["ADM", "SUPERVISOR", "MEMBRO"]}
      loadingLabel="Carregando suas chaves de API..."
      friso={3}
      title="Chaves de API e Agentes MCP"
      subtitle="Gere chaves pessoais revogáveis (axm_...) para conectar seus agentes de IA à plataforma pelo servidor oficial axioma-mcp."
      deniedHeading="Apenas equipe, supervisão e ADM podem emitir chaves de API"
    >
      {(user) => <ApiKeysPanel currentUser={user} />}
    </PortalRoleGate>
  );
}
