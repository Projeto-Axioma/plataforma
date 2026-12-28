"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import BaseDoMapa from "@/components/mapa/BaseDoMapa";
import MapaDosAlunos from "@/components/mapa/MapaDosAlunos";
import { BAIRROS_DO_RIO, MUNICIPIOS_METROPOLITANOS } from "@/data/localidades";
import {
  ApiError,
  getAdminStudentOrigins,
  revalidatePublicPaths,
  updateAdminApplication,
  updateAdminEdition,
  type AdminStudentOrigins,
} from "@/lib/api";

/** Registro do início das aulas, que põe o mapa de onde vêm os alunos na página inicial. */
export default function ClassesStartPanel() {
  const [origins, setOrigins] = useState<AdminStudentOrigins | null>(null);
  const [busy, setBusy] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    getAdminStudentOrigins()
      .then(setOrigins)
      .catch((error) => setErrorMessage(errorText(error)));
  }, []);

  /** Faz a mudança, lê como ficou e refaz as páginas públicas. */
  async function run(
    change: () => Promise<unknown>,
    message: (updated: AdminStudentOrigins) => string,
  ) {
    setBusy(true);
    setFeedback(null);
    setErrorMessage(null);
    try {
      await change();
      const updated = await getAdminStudentOrigins();
      setOrigins(updated);
      await revalidatePublicPaths(["/", "/selecao"]);
      setFeedback(message(updated));
    } catch (error) {
      setErrorMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  function handleCorrection(
    event: FormEvent<HTMLFormElement>,
    applicationId: string,
  ) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    run(
      () =>
        updateAdminApplication(applicationId, {
          city: String(data.get("city")),
          neighborhood: String(data.get("neighborhood")).trim() || undefined,
        }),
      ({ unplaced }) =>
        unplaced.some((student) => student.application_id === applicationId)
          ? "Lugar salvo, mas o mapa ainda não o reconhece. Use um nome da lista de sugestões."
          : "Lugar corrigido: o aluno entrou no mapa.",
    );
  }

  if (!origins) {
    return errorMessage ? (
      <p role="alert" className="aviso aviso-erro">
        {errorMessage}
      </p>
    ) : null;
  }

  const {
    edition_id: editionId,
    edition_code: code,
    classes_started: started,
    enrolled,
    unplaced,
    preview,
  } = origins;

  return (
    <section className="cartao p-6" aria-labelledby="inicio-das-aulas">
      <h2
        id="inicio-das-aulas"
        className="font-display text-lg font-semibold text-secondary"
      >
        Início das aulas e mapa dos alunos
      </h2>
      <p className="mt-1 max-w-3xl text-sm text-text">
        {started
          ? `As aulas do Ciclo ${code} começaram. ${
              preview
                ? "O mapa de onde vêm os alunos está na página inicial e acompanha as matrículas."
                : MIN_STUDENTS_NOTICE
            }`
          : `Quando as aulas do Ciclo ${code} começarem, registre aqui. O site passa a dizer que o ciclo está em andamento, e a página inicial ganha o mapa de onde vêm os alunos matriculados.`}
      </p>
      <p className="mt-2 max-w-3xl text-sm text-text">
        {enrolled === 0
          ? "Ainda não há matrícula confirmada neste ciclo."
          : `${enrolled - unplaced.length} de ${enrolled} matriculados estão no mapa.`}
        {!started && enrolled > 0 && !preview && ` ${MIN_STUDENTS_NOTICE}`}
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        {started ? (
          <>
            {preview && (
              <Link
                href="/#de-onde-vem"
                className="botao-mini botao-principal"
              >
                Ver no site
              </Link>
            )}
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                run(
                  () => updateAdminEdition(editionId, { status: "planejada" }),
                  () => "Registro desfeito. O mapa saiu da página inicial.",
                )
              }
              className="botao-mini botao-contorno"
            >
              {busy ? "Aguarde..." : "Desfazer registro"}
            </button>
          </>
        ) : (
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              run(
                () => updateAdminEdition(editionId, { status: "em_andamento" }),
                (updated) =>
                  updated.preview
                    ? "Início das aulas registrado. O mapa já está na página inicial."
                    : "Início das aulas registrado.",
              )
            }
            className="botao-mini botao-principal"
          >
            {busy ? "Aguarde..." : "Registrar início das aulas"}
          </button>
        )}
        {preview && (
          <button
            type="button"
            aria-expanded={showPreview}
            onClick={() => setShowPreview(!showPreview)}
            className="botao-mini botao-contorno"
          >
            {showPreview ? "Fechar prévia" : "Ver prévia do mapa"}
          </button>
        )}
      </div>

      {feedback && (
        <p role="status" className="aviso aviso-ok mt-4">
          {feedback}
        </p>
      )}
      {errorMessage && (
        <p role="alert" className="aviso aviso-erro mt-4">
          {errorMessage}
        </p>
      )}

      {preview && showPreview && (
        <div className="cartao-item mt-5 p-4 sm:p-5">
          <MapaDosAlunos origens={preview}>
            <BaseDoMapa />
          </MapaDosAlunos>
        </div>
      )}

      {unplaced.length > 0 && (
        <>
          <h3 className="mt-6 font-display text-base font-semibold text-secondary">
            Lugares que o mapa não reconheceu
          </h3>
          <p className="mt-1 max-w-3xl text-sm text-text">
            Corrija o município ou o bairro para o aluno entrar no mapa. Quem
            mora fora do estado do Rio não aparece nele.
          </p>
          <ul className="mt-3 divide-y divide-secondary/15 border-y border-secondary/15">
            {unplaced.map((student) => (
              <li key={student.application_id}>
                <form
                  onSubmit={(event) =>
                    handleCorrection(event, student.application_id)
                  }
                  className="flex flex-wrap items-end gap-3 py-3"
                >
                  <p className="basis-full self-center text-[0.9375rem] font-medium lg:basis-56">
                    {student.name}
                  </p>
                  <label className="min-w-0 flex-1 basis-44">
                    <span className="rotulo-campo mb-1">Município</span>
                    <input
                      name="city"
                      type="text"
                      required
                      minLength={2}
                      maxLength={80}
                      list="municipios-do-mapa"
                      defaultValue={student.city ?? ""}
                      className="campo-compacto"
                    />
                  </label>
                  <label className="min-w-0 flex-1 basis-44">
                    <span className="rotulo-campo mb-1">Bairro</span>
                    <input
                      name="neighborhood"
                      type="text"
                      minLength={2}
                      maxLength={120}
                      list="bairros-do-mapa"
                      defaultValue={student.neighborhood ?? ""}
                      className="campo-compacto"
                    />
                  </label>
                  <button
                    type="submit"
                    disabled={busy}
                    className="botao-mini botao-contorno"
                  >
                    Salvar
                  </button>
                </form>
              </li>
            ))}
          </ul>
          <datalist id="municipios-do-mapa">
            {MUNICIPIOS_METROPOLITANOS.map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
          <datalist id="bairros-do-mapa">
            {BAIRROS_DO_RIO.map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
        </>
      )}
    </section>
  );
}

/** O piso fica na API (`MIN_STUDENTS_ON_MAP`). */
const MIN_STUDENTS_NOTICE =
  "O mapa só aparece com pelo menos 5 alunos nele, para não expor ninguém.";

function errorText(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Não foi possível falar com o site agora. Tente de novo.";
}
