import math
from uuid import UUID

from fastapi import HTTPException, status

from app.models.academic import Assessment, Grade


def resolve_grade_score(
    assessment: Assessment,
    explicit_score: float | None,
    question_scores_json: dict[str, float],
) -> float:
    """Resolve nota final (direta ou soma por questão) respeitando max_score."""
    for key, val in question_scores_json.items():
        if not math.isfinite(val) or val < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A pontuação da questão '{key}' deve ser maior ou igual a zero.",
            )

    if explicit_score is None:
        if not question_scores_json:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Informe a nota total ou a pontuação por questão.",
            )
        computed = round(sum(question_scores_json.values()), 2)
    else:
        if not math.isfinite(explicit_score):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nota informada inválida.",
            )
        computed = round(explicit_score, 2)

    if computed < 0 or computed > assessment.max_score:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"A nota calculada ({computed}) deve ficar entre 0 e "
                f"{assessment.max_score}."
            ),
        )
    return computed


def compute_weighted_average(
    assessments: list[Assessment],
    grades_by_assessment_id: dict[UUID, Grade],
) -> float | None:
    """Calcula a média ponderada das avaliações já lançadas para o estudante."""
    weighted_sum = 0.0
    total_weight = 0.0

    for assessment in assessments:
        grade = grades_by_assessment_id.get(assessment.id)
        if grade is None or assessment.weight <= 0:
            continue
        normalized = (grade.score / assessment.max_score) * 10.0 if assessment.max_score else 0.0
        weighted_sum += normalized * assessment.weight
        total_weight += assessment.weight

    if total_weight <= 0:
        return None
    return round(weighted_sum / total_weight, 2)
