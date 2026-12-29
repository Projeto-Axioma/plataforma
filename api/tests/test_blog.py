"""Postulado: quem escreve, quem publica, o que fica público e as imagens dos textos."""

from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.blog import MAX_IMAGES_PER_POST
from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.blog import BlogImage, BlogPost
from app.models.user import UserRole
from app.services.blog import reading_minutes
from tests.turma import Person, School

API = "/api/v1/blog"
CONTENT = {
    "title": "Frases de Escher",
    "summary": "Uma escada impossível em uma frase.",
    "body": "Se $h_1 < h_1$, algo está **errado**.",
    "area": "matematica",
    "author_name": "Marina Souza",
    "author_about": "aluna do curso de Análise",
}


class Blog:
    """O blog pela API, com a pessoa de cada pedido no primeiro argumento."""

    def __init__(self, client: AsyncClient, member: Person, adm: Person) -> None:
        self.client = client
        self.member = member
        self.adm = adm

    async def call(self, person: Person | None, method: str, path: str, **kwargs) -> Response:
        headers = person.headers if person else {}
        return await self.client.request(method, API + path, headers=headers, **kwargs)

    async def ok(self, person: Person | None, method: str, path: str, **kwargs) -> dict:
        resp = await self.call(person, method, path, **kwargs)
        assert resp.is_success, resp.text
        return resp.json() if resp.content else {}

    async def write(self, person: Person, **changes: object) -> dict:
        """Cria um texto completo, ainda como rascunho."""
        post = await self.ok(person, "POST", "/editor/posts", json={"title": CONTENT["title"]})
        return await self.save(person, post, **changes)

    async def save(self, person: Person, post: dict, **changes: object) -> dict:
        content = {name: post[name] or CONTENT[name] for name in CONTENT} | changes
        body = {"version": post["version"], **content}
        return await self.ok(person, "PUT", f"/editor/posts/{post['id']}", json=body)

    async def try_move(self, person: Person, post: dict, to: str, **extra: str) -> Response:
        body = {"version": post["version"], "status": to, **extra}
        return await self.call(person, "PUT", f"/editor/posts/{post['id']}/status", json=body)

    async def move(self, person: Person, post: dict, to: str, **extra: str) -> dict:
        resp = await self.try_move(person, post, to, **extra)
        assert resp.status_code == 200, resp.text
        return resp.json()

    async def published(self) -> list[dict]:
        return await self.ok(None, "GET", "/posts")

    async def add_image(self, post: dict, size: tuple[int, int] = (3000, 1500)) -> Response:
        raw = BytesIO()
        Image.new("RGB", size, "navy").save(raw, "PNG")
        files = {"file": ("figura.png", raw.getvalue(), "image/png")}
        return await self.call(
            self.member, "POST", f"/editor/posts/{post['id']}/images", files=files
        )


@pytest.fixture
async def school(client: AsyncClient, db_session: AsyncSession, test_settings: Settings) -> School:
    return await School.open(db_session, test_settings)


@pytest.fixture
async def blog(client: AsyncClient, school: School) -> Blog:
    member = await school.staff("Bruno Membro")
    return Blog(client, member, await school.staff("Alice Adm", UserRole.ADM))


async def test_from_draft_to_published(blog: Blog) -> None:
    post = await blog.ok(blog.member, "POST", "/editor/posts", json={"title": "Frases de Escher"})
    # Quem cria assina, até trocar pelo nome de quem escreveu.
    assert (post["status"], post["author_name"]) == ("rascunho", "Bruno Membro")
    post = await blog.save(blog.member, post, author_name="Marina Souza")
    assert await blog.published() == []
    assert (await blog.call(None, "GET", f"/posts/{post['slug']}")).status_code == 404

    post = await blog.move(blog.member, post, "em_revisao")
    assert await blog.published() == []
    post = await blog.move(blog.adm, post, "publicado")
    card = (await blog.published())[0]
    assert (card["slug"], card["author_name"]) == ("frases-de-escher", "Marina Souza")
    assert card["reading_minutes"] == 1 and "body" not in card
    page = await blog.ok(None, "GET", "/posts/frases-de-escher")
    assert (page["body"], page["images"]) == (CONTENT["body"], [])


async def test_only_an_adm_touches_what_is_public(blog: Blog, db_session: AsyncSession) -> None:
    post = await blog.write(blog.member)
    assert (await blog.try_move(blog.member, post, "publicado")).status_code == 403
    post = await blog.move(blog.adm, post, "publicado")

    path = f"/editor/posts/{post['id']}"
    changed = {"version": post["version"], **CONTENT, "summary": "Outro resumo."}
    assert (await blog.call(blog.member, "PUT", path, json=changed)).status_code == 403
    assert (await blog.try_move(blog.member, post, "rascunho")).status_code == 403
    post = await blog.save(blog.adm, post, summary="Outro resumo.")
    assert (await blog.published())[0]["summary"] == "Outro resumo."
    # Nem o ADM deixa no ar um texto pela metade.
    incomplete = {"version": post["version"], **CONTENT, "summary": " "}
    resp = await blog.call(blog.adm, "PUT", path, json=incomplete)
    assert (resp.status_code, resp.json()["detail"]) == (400, "Antes, preencha o resumo.")

    actions = select(AuditLog.action).where(AuditLog.action.like("blog.%"))
    assert set(await db_session.scalars(actions)) == {
        "blog.status_changed",
        "blog.published_post_changed",
    }


async def test_the_reviewer_sends_it_back_with_a_note(blog: Blog) -> None:
    post = await blog.move(blog.member, await blog.write(blog.member), "em_revisao")
    post = await blog.move(blog.adm, post, "rascunho", review_note=" Falta a fonte. ")
    assert (post["status"], post["review_note"]) == ("rascunho", "Falta a fonte.")
    post = await blog.move(blog.member, post, "em_revisao")
    assert post["review_note"] is None


async def test_an_incomplete_text_does_not_go_forward(blog: Blog) -> None:
    post = await blog.ok(blog.member, "POST", "/editor/posts", json={"title": "Só o título"})
    resp = await blog.try_move(blog.member, post, "em_revisao")
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Antes, preencha o resumo e o texto."
    post = await blog.save(blog.member, post, body=" \n")
    resp = await blog.try_move(blog.adm, post, "publicado")
    assert (resp.status_code, resp.json()["detail"]) == (400, "Antes, preencha o texto.")


async def test_two_people_on_the_same_text(blog: Blog) -> None:
    """Quem abriu antes não grava por cima, e o ADM não publica o que não leu."""
    opened = await blog.move(blog.member, await blog.write(blog.member), "em_revisao")
    latest = await blog.save(blog.member, opened, summary="Mudou depois da leitura.")
    stale = {"version": opened["version"], **CONTENT}
    path = f"/editor/posts/{opened['id']}"
    resp = await blog.call(blog.adm, "PUT", path, json=stale)
    assert resp.status_code == 409 and "Outra pessoa mudou" in resp.json()["detail"]
    assert (await blog.try_move(blog.adm, opened, "publicado")).status_code == 409
    await blog.move(blog.adm, latest, "publicado")
    assert (await blog.try_move(blog.adm, latest, "rascunho")).status_code == 409


async def test_the_address_follows_the_title_until_published(blog: Blog) -> None:
    first = await blog.write(blog.member)
    second = await blog.write(blog.member)
    third = await blog.write(blog.member)
    slugs = [post["slug"] for post in (first, second, third)]
    assert slugs == ["frases-de-escher", "frases-de-escher-2", "frases-de-escher-3"]
    # Gravar de novo não troca o endereço por causa do próprio texto.
    second = await blog.save(blog.member, second)
    assert second["slug"] == "frases-de-escher-2"
    second = await blog.save(blog.member, second, title="A gota d'água")
    assert second["slug"] == "a-gota-d-agua"
    second = await blog.move(blog.adm, second, "publicado")
    second = await blog.save(blog.adm, second, title="A última gota")
    assert second["slug"] == "a-gota-d-agua"


def _moment(value: str) -> datetime:
    """A hora em UTC: o SQLite devolve sem o fuso, e o PostgreSQL no fuso do servidor."""
    moment = datetime.fromisoformat(value)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


async def test_leaving_and_coming_back_keeps_the_date(blog: Blog) -> None:
    post = await blog.move(blog.adm, await blog.write(blog.member), "publicado")
    first_date = post["published_at"]
    assert (await blog.call(blog.adm, "DELETE", f"/editor/posts/{post['id']}")).status_code == 409
    post = await blog.move(blog.adm, post, "rascunho")
    assert await blog.published() == []
    post = await blog.move(blog.adm, post, "publicado")
    assert _moment(post["published_at"]) == _moment(first_date)


async def test_newest_first(blog: Blog) -> None:
    for title in ("Primeiro texto", "Segundo texto"):
        await blog.move(blog.adm, await blog.write(blog.member, title=title), "publicado")
    assert [post["title"] for post in await blog.published()] == ["Segundo texto", "Primeiro texto"]


async def test_deleting(blog: Blog, school: School, db_session: AsyncSession) -> None:
    other = await school.staff("Clara Colega")
    post = await blog.write(blog.member)
    path = f"/editor/posts/{post['id']}"
    assert (await blog.call(other, "DELETE", path)).status_code == 403
    await blog.ok(blog.member, "DELETE", path)
    assert (await blog.call(blog.member, "GET", path)).status_code == 404
    mine = await blog.write(blog.member)
    await blog.ok(blog.adm, "DELETE", f"/editor/posts/{mine['id']}")
    assert (await db_session.scalars(select(BlogPost.id))).all() == []


async def test_images_become_public_only_with_the_text(
    blog: Blog, db_session: AsyncSession
) -> None:
    post = await blog.write(blog.member)
    used, unused = [(await blog.add_image(post)).json() for _ in range(2)]
    from_other = (await blog.add_image(await blog.write(blog.member))).json()
    assert (used["width"], used["height"]) == (1600, 800)
    public, draft = f"/images/{used['id']}", f"/editor/images/{used['id']}"
    assert (await blog.call(None, "GET", public)).status_code == 404
    assert (await blog.call(None, "GET", draft)).status_code == 401
    resp = await blog.call(blog.member, "GET", draft)
    assert (resp.status_code, resp.headers["content-type"]) == (200, "image/jpeg")
    assert resp.headers["cache-control"].startswith("private")

    body = f"Veja: ![Escada](imagem:{used['id']} \"Escada. Desenho da autora\")"
    post = await blog.move(blog.adm, await blog.save(blog.member, post, body=body), "publicado")
    # A imagem que ficou de fora do texto não vai ao ar com ele.
    assert [image["id"] for image in post["images"]] == [used["id"]]
    assert (await blog.call(None, "GET", f"/images/{unused['id']}")).status_code == 404
    resp = await blog.call(None, "GET", public)
    assert (resp.status_code, resp.headers["cache-control"]) == (200, "public, max-age=86400")
    page = await blog.ok(None, "GET", f"/posts/{post['slug']}")
    assert page["images"] == [used]
    # A do outro rascunho continua lá, e continua fechada.
    path = f"/images/{from_other['id']}"
    assert (await blog.call(blog.member, "GET", "/editor" + path)).status_code == 200
    assert (await blog.call(None, "GET", path)).status_code == 404

    # Uma imagem nova já nasceria pública: em um texto no ar, só um ADM acrescenta.
    assert (await blog.add_image(post, (10, 10))).status_code == 403
    post = await blog.save(blog.adm, post, body="Sem figura.")
    left = (await db_session.scalars(select(BlogImage.id))).all()
    assert left == [UUID(from_other["id"])]
    await blog.move(blog.adm, post, "rascunho")
    assert (await blog.call(None, "GET", public)).status_code == 404


async def test_what_is_not_an_image_is_refused(blog: Blog, db_session: AsyncSession) -> None:
    post = await blog.write(blog.member)
    path = f"/editor/posts/{post['id']}/images"
    files = {"file": ("figura.png", b"<svg onload=alert(1)>", "image/png")}
    assert (await blog.call(blog.member, "POST", path, files=files)).status_code == 400
    db_session.add_all(
        BlogImage(post_id=UUID(post["id"]), data=b"x", width=1, height=1)
        for _ in range(MAX_IMAGES_PER_POST)
    )
    await db_session.commit()
    assert (await blog.add_image(post, (10, 10))).status_code == 409


async def test_who_gets_in(blog: Blog, school: School) -> None:
    post = await blog.write(blog.member)
    supervisor = await school.staff("Sílvia", UserRole.SUPERVISOR)
    student = await school.student("Ana", "analise")
    routes = [
        ("GET", "/editor/posts"),
        ("POST", "/editor/posts"),
        ("GET", f"/editor/posts/{post['id']}"),
        ("PUT", f"/editor/posts/{post['id']}"),
        ("PUT", f"/editor/posts/{post['id']}/status"),
        ("DELETE", f"/editor/posts/{post['id']}"),
        ("POST", f"/editor/posts/{post['id']}/images"),
        ("GET", f"/editor/images/{uuid4()}"),
    ]
    for method, path in routes:
        for person, expected in ((None, 401), (student, 403), (supervisor, 403)):
            assert (await blog.call(person, method, path)).status_code == expected, path
    listed = await blog.ok(blog.member, "GET", "/editor/posts")
    assert [item["title"] for item in listed] == [CONTENT["title"]]


def test_reading_time() -> None:
    assert [reading_minutes("palavra " * words) for words in (0, 40, 350, 1000)] == [1, 1, 2, 5]
