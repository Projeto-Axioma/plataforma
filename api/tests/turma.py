"""Pessoas e turmas prontas para os testes de fórum, atividades e notas."""

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import create_access_token
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import AuthProvider, User, UserRole


@dataclass
class Person:
    id: UUID
    # Sessão da pessoa, para mandar em cada requisição sem trocar de login.
    headers: dict[str, str]


@dataclass
class School:
    """Cria pessoas em um banco que já tem a edição e as turmas."""

    db: AsyncSession
    settings: Settings
    courses: dict[str, UUID] = field(default_factory=dict)

    @classmethod
    async def open(cls, db: AsyncSession, settings: Settings) -> "School":
        courses = (await db.execute(select(Course.slug, Course.id))).all()
        return cls(db, settings, {slug: course_id for slug, course_id in courses})

    async def student(
        self,
        name: str,
        *classes: str,
        status: ApplicationStatus = ApplicationStatus.MATRICULADO,
    ) -> Person:
        """Aluno das turmas dadas (até duas, como em dois cursos longos)."""
        person = await self._person(name, UserRole.ALUNO)
        edition_id = await self.db.scalar(select(Course.edition_id).limit(1))
        first, second = (*classes, None, None)[:2]
        self.db.add(
            Application(
                edition_id=edition_id,
                user_id=person.id,
                modality=CourseModality.EXTENSIVO,
                assigned_course_id=self.courses[first] if first else None,
                assigned_second_course_id=self.courses[second] if second else None,
                school_name="Escola",
                school_type=SchoolType.PUBLICA,
                grade_level=GradeLevel.EM_2,
                birth_date=date(2010, 5, 2),
                status=status,
            )
        )
        await self.db.commit()
        return person

    async def staff(self, name: str, role: UserRole = UserRole.MEMBRO) -> Person:
        person = await self._person(name, role)
        await self.db.commit()
        return person

    async def _person(self, name: str, role: UserRole) -> Person:
        user = User(
            email=f"{name.lower().replace(' ', '.')}@exemplo.org",
            full_name=name,
            role=role,
            auth_provider=AuthProvider.LOCAL,
            is_active=True,
        )
        self.db.add(user)
        await self.db.flush()
        token = create_access_token(user.id, role, self.settings)
        return Person(user.id, {"Authorization": f"Bearer {token}"})
