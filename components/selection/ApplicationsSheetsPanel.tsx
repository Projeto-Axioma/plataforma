"use client";

import DriveLinkPanel from "@/components/painel/DriveLinkPanel";
import {
  getApplicationsSheet,
  linkApplicationsSheet,
  pushApplicationsSheet,
  type ApplicationsSheetsResponse,
} from "@/lib/api";

const SYNC_DATE_FORMAT = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

function sentMessage(sheet: ApplicationsSheetsResponse): string {
  return `Planilha atualizada. Inscrições enviadas: ${sheet.applications_count}.`;
}

/** Vínculo com a planilha restrita do Drive que recebe as inscrições. */
export default function ApplicationsSheetsPanel() {
  return (
    <DriveLinkPanel
      title="Planilha das inscrições no Drive"
      load={getApplicationsSheet}
      link={linkApplicationsSheet}
      push={pushApplicationsSheet}
      howToLink={() =>
        'Vincule uma planilha para as inscrições chegarem ao Drive. Ela terá dados pessoais de menores de idade: deixe o acesso geral em "Restrito" e compartilhe só esse arquivo, como Editor, com a conta do site:'
      }
      linked={(sheet) => (
        <>
          Cada inscrição nova e cada mudança de situação chegam sozinhas à aba{" "}
          <strong>{sheet.tab_name}</strong>. Como essa aba é reescrita a cada
          envio, faça anotações em outra.{" "}
          {sheet.last_synced_at &&
            `Último envio: ${SYNC_DATE_FORMAT.format(new Date(sheet.last_synced_at))}.`}
        </>
      )}
      addressLabel="Endereço da planilha no Google Drive"
      addressPlaceholder="https://docs.google.com/spreadsheets/d/..."
      linkLabel="Vincular e enviar"
      pushLabel="Atualizar agora"
      linkedMessage={sentMessage}
      pushedMessage={sentMessage}
      unlinkedMessage="Vínculo desfeito. A planilha continua no Drive, mas não recebe mais as inscrições."
    />
  );
}
