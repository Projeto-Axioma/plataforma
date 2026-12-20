"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import PortalSectionFrame from "@/components/academic/PortalSectionFrame";
import { MATERIAL_CATEGORY_META } from "@/lib/academic-labels";
import { safeHttpUrl } from "@/lib/safe-url";
import {
  ApiError,
  createCourseMaterial,
  deleteCourseMaterial,
  listAcademicCourses,
  listCourseMaterials,
  updateCourseMaterial,
  type AcademicCourseSummary,
  type AuthUser,
  type CourseMaterialPublic,
  type MaterialCategory,
} from "@/lib/api";

function MaterialsContent({ user }: { user: AuthUser }) {
  const isStaff = user.role === "ADM" || user.role === "MEMBRO";

  const [courses, setCourses] = useState<AcademicCourseSummary[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [materials, setMaterials] = useState<CourseMaterialPublic[]>([]);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<MaterialCategory>("nota_aula");
  const [githubPath, setGithubPath] = useState("");
  const [externalUrl, setExternalUrl] = useState(
    "https://github.com/Projeto-Axioma/aulas",
  );
  const [isReleased, setIsReleased] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadMaterials = useCallback(async (courseId: string) => {
    try {
      const list = await listCourseMaterials(courseId);
      setMaterials(list);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao carregar materiais da turma.",
      );
    }
  }, []);

  useEffect(() => {
    let active = true;

    async function init() {
      try {
        const list = await listAcademicCourses();
        if (!active) return;
        setCourses(list);
        const initial =
          list.find((c) => c.enrolled_count > 0) ?? list[0] ?? null;
        if (initial) {
          setSelectedCourseId(initial.id);
          await loadMaterials(initial.id);
        }
      } catch (error) {
        if (!active) return;
        setErrorMessage(
          error instanceof ApiError
            ? error.message
            : "Não foi possível carregar as turmas.",
        );
      }
    }

    init();
    return () => {
      active = false;
    };
  }, [loadMaterials]);

  async function handleSelectCourse(courseId: string) {
    setSelectedCourseId(courseId);
    setFeedback(null);
    setErrorMessage(null);
    await loadMaterials(courseId);
  }

  async function handleCreateMaterial(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedCourseId) return;
    setFeedback(null);
    setErrorMessage(null);
    setSubmitting(true);
    try {
      await createCourseMaterial(selectedCourseId, {
        title,
        category,
        github_path: githubPath.trim() || null,
        external_url: externalUrl,
        is_released: isReleased,
      });
      setTitle("");
      setGithubPath("");
      setFeedback("Material adicionado à turma.");
      await loadMaterials(selectedCourseId);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Não foi possível adicionar o material.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleRelease(material: CourseMaterialPublic) {
    setFeedback(null);
    setErrorMessage(null);
    try {
      const updated = await updateCourseMaterial(material.id, {
        is_released: !material.is_released,
      });
      setMaterials((prev) =>
        prev.map((m) => (m.id === updated.id ? updated : m)),
      );
      setFeedback(
        updated.is_released
          ? `"${updated.title}" liberado para os estudantes.`
          : `"${updated.title}" ocultado dos estudantes.`,
      );
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao alterar visibilidade.",
      );
    }
  }

  async function handleDelete(materialId: string) {
    setFeedback(null);
    setErrorMessage(null);
    try {
      await deleteCourseMaterial(materialId);
      setMaterials((prev) => prev.filter((m) => m.id !== materialId));
      setFeedback("Material removido.");
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Erro ao remover material.",
      );
    }
  }

  if (courses.length === 0) {
    return (
      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6 text-sm text-text/75">
        Nenhuma turma ativa vinculada à sua conta no momento.
      </section>
    );
  }

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          role="status"
          className="rounded-tr-[1.25rem] border border-computacao/35 bg-computacao/12 px-4 py-3 text-sm font-medium text-secondary"
        >
          {feedback}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="rounded-tr-[1.25rem] border border-fisica/35 bg-fisica/10 px-4 py-3 text-sm font-medium text-fisica"
        >
          {errorMessage}
        </div>
      )}

      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
        <label
          htmlFor="materials-course-select"
          className="block text-sm font-semibold text-secondary/80"
        >
          Turma
        </label>
        <select
          id="materials-course-select"
          value={selectedCourseId}
          onChange={(event) => handleSelectCourse(event.target.value)}
          className="mt-1.5 w-full max-w-md rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2.5 text-sm font-semibold text-secondary focus:border-secondary"
        >
          {courses.map((course) => (
            <option key={course.id} value={course.id}>
              {course.name}
            </option>
          ))}
        </select>
      </section>

      <section className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6">
        <h2 className="font-display text-xl font-semibold text-text">
          Acervo pedagógico (Projeto-Axioma/aulas)
        </h2>

        {materials.length === 0 ? (
          <p className="mt-3 text-sm text-text/75">
            Nenhum material liberado nesta turma ainda.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {materials.map((item) => {
              const catMeta = MATERIAL_CATEGORY_META[item.category];
              return (
                <article
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-tr-[1.25rem] border border-secondary/15 bg-surface p-4"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`rounded-tl-[0.6rem] border px-2.5 py-0.5 text-sm font-medium ${catMeta.badgeClass}`}
                      >
                        {catMeta.label}
                      </span>
                      {isStaff && (
                        <span
                          className={`rounded-tl-[0.6rem] border px-2.5 py-0.5 text-sm font-medium ${
                            item.is_released
                              ? "border-computacao/40 bg-computacao/15 text-secondary"
                              : "border-dados/45 bg-dados/15 text-secondary"
                          }`}
                        >
                          {item.is_released
                            ? "Liberado para alunos"
                            : "Oculto (rascunho/prova)"}
                        </span>
                      )}
                    </div>
                    <h3 className="mt-1.5 font-display text-base font-semibold text-text">
                      {item.title}
                    </h3>
                    {item.github_path && (
                      <p className="mt-0.5 text-sm text-text/70">
                        {item.github_path}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {safeHttpUrl(item.external_url) && (
                      <a
                        href={safeHttpUrl(item.external_url)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="font-display rounded-tl-[0.95rem] bg-secondary px-3.5 py-1.5 text-sm font-medium text-white hover:bg-text transition-colors"
                      >
                        Abrir material
                      </a>
                    )}
                    {isStaff && (
                      <>
                        <button
                          type="button"
                          onClick={() => handleToggleRelease(item)}
                          className="font-display rounded-tr-[0.95rem] border border-secondary/25 bg-surface px-3 py-1.5 text-sm font-medium text-secondary hover:border-secondary transition-colors"
                        >
                          {item.is_released ? "Ocultar" : "Liberar"}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(item.id)}
                          className="font-display rounded-tr-[0.95rem] border border-fisica/35 bg-surface px-3 py-1.5 text-sm font-medium text-fisica hover:bg-fisica/10 transition-colors"
                        >
                          Excluir
                        </button>
                      </>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {isStaff && (
        <form
          onSubmit={handleCreateMaterial}
          className="rounded-tr-[2rem] border border-secondary/15 bg-background p-6"
        >
          <h3 className="font-display text-lg font-semibold text-text">
            Vincular novo material do acervo
          </h3>
          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="mat-title"
                className="block text-sm font-semibold text-secondary/80"
              >
                Título
              </label>
              <input
                id="mat-title"
                type="text"
                required
                minLength={2}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="Ex.: Lista 02 — Distribuições Discretas"
                className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
              />
            </div>

            <div>
              <label
                htmlFor="mat-category"
                className="block text-sm font-semibold text-secondary/80"
              >
                Categoria
              </label>
              <select
                id="mat-category"
                value={category}
                onChange={(event) => {
                  const nextCat = event.target.value as MaterialCategory;
                  setCategory(nextCat);
                  setIsReleased(nextCat !== "prova" && nextCat !== "gabarito");
                }}
                className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
              >
                {Object.entries(MATERIAL_CATEGORY_META).map(([k, meta]) => (
                  <option key={k} value={k}>
                    {meta.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="mat-gh-path"
                className="block text-sm font-semibold text-secondary/80"
              >
                Caminho relativo em Projeto-Axioma/aulas
              </label>
              <input
                id="mat-gh-path"
                type="text"
                value={githubPath}
                onChange={(event) => setGithubPath(event.target.value)}
                placeholder="Ex.: Extensivos/Calculo-com-Probabilidade/Exercicios/lista02.pdf"
                className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
              />
            </div>

            <div>
              <label
                htmlFor="mat-url"
                className="block text-sm font-semibold text-secondary/80"
              >
                URL completa (https://...)
              </label>
              <input
                id="mat-url"
                type="url"
                required
                value={externalUrl}
                onChange={(event) => setExternalUrl(event.target.value)}
                className="mt-1 w-full rounded-tr-[0.95rem] border-2 border-secondary/45 bg-surface px-3 py-2 text-sm focus:border-secondary"
              />
            </div>
          </div>

          <label className="mt-4 flex cursor-pointer items-center gap-2 text-sm font-semibold text-secondary">
            <input
              type="checkbox"
              checked={isReleased}
              onChange={(event) => setIsReleased(event.target.checked)}
              className="h-4 w-4 accent-primary"
            />
            Já liberar para estudantes matriculados (provas e gabaritos nascem
            desmarcados)
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="font-display mt-4 rounded-tl-[0.95rem] bg-secondary px-5 py-2 text-sm font-medium text-white hover:bg-text disabled:opacity-55 transition-colors"
          >
            {submitting ? "Salvando..." : "Adicionar material"}
          </button>
        </form>
      )}
    </div>
  );
}

export default function MaterialsWorkspace() {
  return (
    <PortalSectionFrame
      allowedRoles={["ALUNO", "MEMBRO", "ADM"]}
      friso={3}
      title="Materiais das Turmas"
      subtitle="Notas de aula, listas de exercícios e controle explícito de liberação de provas e gabaritos vinculados a Projeto-Axioma/aulas."
    >
      {(user) => <MaterialsContent user={user} />}
    </PortalSectionFrame>
  );
}
