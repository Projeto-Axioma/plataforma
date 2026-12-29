"use client";

import DriveLinkPanel from "@/components/painel/DriveLinkPanel";
import {
  getDocumentsFolder,
  linkDocumentsFolder,
  pushWaitingDocuments,
} from "@/lib/api";

/** Vínculo com a pasta de drive compartilhado que recebe os documentos de matrícula. */
export default function DocumentsDrivePanel() {
  return (
    <DriveLinkPanel
      title="Documentos de matrícula no Drive"
      load={getDocumentsFolder}
      link={linkDocumentsFolder}
      push={pushWaitingDocuments}
      howToLink={(folder) => (
        <>
          Vincule uma pasta antes da convocação, para os documentos irem para o
          Drive. Sem ela, eles ficam no banco de dados do site, que tem pouco
          espaço. Arquivos à espera: <strong>{folder.waiting_count}</strong>. A
          pasta precisa estar em um drive compartilhado com acesso só da
          coordenação, porque o Google não deixa o site guardar arquivos em um
          Meu Drive. Adicione esta conta ao drive, como Colaborador:
        </>
      )}
      linked={(folder) => (
        <>
          Cada documento dos convocados vai para a pasta em um arquivo com o
          nome do aluno. A conferência continua nesta tela. Arquivos à espera:{" "}
          <strong>{folder.waiting_count}</strong>.
        </>
      )}
      addressLabel="Endereço da pasta no Google Drive"
      addressPlaceholder="https://drive.google.com/drive/folders/..."
      linkLabel="Vincular pasta"
      pushLabel="Enviar agora"
      linkedMessage={(folder) =>
        folder.waiting_count > 0
          ? "Pasta vinculada. Os arquivos à espera estão a caminho do Drive."
          : "Pasta vinculada. Os próximos documentos vão para ela."
      }
      pushedMessage={(folder) =>
        folder.waiting_count > 0
          ? "Ainda há arquivos à espera. Clique de novo para enviar o restante."
          : "Tudo enviado. Nenhum arquivo à espera."
      }
      unlinkedMessage="Vínculo desfeito. O que já foi continua no Drive, e os próximos documentos ficam no banco de dados do site."
    />
  );
}
