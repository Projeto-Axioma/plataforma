"""O site usa "curso longo"; perfis antigos ainda guardam "Curso extensivo"."""

from app.models.team import TeamSection
from app.services.team_profiles import normalize_roles, public_headline, suggest_section


def test_formulario_vira_curso_longo() -> None:
    assert normalize_roles(["Professor(a) de curso extensivo"]) == ["Curso longo"]


def test_rotulo_antigo_gravado_vira_curso_longo_sem_duplicar() -> None:
    assert normalize_roles(["Minicursos", "Curso extensivo", "Curso longo"]) == [
        "Minicursos",
        "Curso longo",
    ]


def test_titulo_antigo_vira_curso_longo() -> None:
    assert (
        public_headline("Minicursos e Curso extensivo · 2025.2 a 2027.1")
        == "Minicursos e Curso longo · 2025.2 a 2027.1"
    )


def test_rotulo_antigo_continua_contando_como_docencia() -> None:
    assert suggest_section(True, ["Curso extensivo"]) == TeamSection.PROFESSORES
